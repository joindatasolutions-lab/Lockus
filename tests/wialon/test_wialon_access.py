"""Exercise Wialon access components with synthetic data and a local database."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from lockus.core.config import Settings
from lockus.db.models.core import AuditLog
from lockus.db.models.customers import Customer, UnitCustomerAssignment
from lockus.db.models.whatsapp_access import WhatsAppAccessState
from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration
from lockus.db.models.wialon_access import WialonUser
from lockus.domain.wialon_users import allowed_units, associate, resolve_customer
from lockus.integrations.wialon.fake import FakeWialonClient
from lockus.integrations.wialon.user_inventory import read_user_inventory
from lockus.messaging import wialon_access_exchange
from lockus.messaging.wialon_access_links import consume_link, issue_link, login_url, valid_link
from lockus.security.rbac import TenantContext
from lockus.services.wialon_access_return import result_page
from tests.support.factories import make_tenant


def test_nonce_lifecycle_and_audit(clean_db: str) -> None:
    now = datetime.now(UTC)
    engine = create_engine(clean_db)
    with Session(engine) as db:
        tenant = make_tenant(db)
        state = WhatsAppAccessState(
            tenant_id=tenant.id, phone_e164="+525555555555", expires_at=now + timedelta(hours=1)
        )
        db.add(state)
        db.flush()
        first, second = issue_link(db, state, now), issue_link(db, state, now)
        assert first is not None and second is not None
        assert not valid_link(db, "unknown", now)
        assert consume_link(db, "unknown", now) is None
        assert valid_link(db, first, now)
        used = consume_link(db, first, now)
        assert used is not None
        assert used.access_state_id == state.id
        assert used.nonce_hash != first
        assert consume_link(db, first, now) is None
        assert consume_link(db, second, now + timedelta(minutes=10)) is None
        db.flush()
        audit = list(db.scalars(select(AuditLog)))
        assert {row.action for row in audit} == {
            "wialon_access.issued",
            "wialon_access.used",
            "wialon_access.rejected",
        }
        assert all(row.detail == {} and row.entity_id not in {first, second} for row in audit)
    engine.dispose()


def test_resolution_order(clean_db: str) -> None:
    engine = create_engine(clean_db)
    with Session(engine) as db:
        context = TenantContext(make_tenant(db).id)
        by_account = Customer(tenant_id=context.tenant_id, name="Account")
        by_user = Customer(tenant_id=context.tenant_id, name="User")
        integration = WialonIntegration(
            tenant_id=context.tenant_id,
            name="Synthetic",
            base_url="https://fake.invalid",
            secret_ref="TEST_TOKEN",
            webhook_secret_ref="TEST_WEBHOOK",
        )
        db.add_all([by_account, by_user, integration])
        db.flush()
        now = datetime.now(UTC)
        assert resolve_customer(db, context, "20", "Synthetic", "1", now) is None
        pending = db.scalar(select(WialonUser))
        assert pending is not None and pending.account_external_id == "1"
        db.add(
            WialonAccount(
                tenant_id=context.tenant_id,
                integration_id=integration.id,
                external_id="1",
                customer_id=by_account.id,
            )
        )
        db.flush()
        assert resolve_customer(db, context, "20", "Synthetic", "1", now) == by_account.id
        associate(db, context, pending.id, by_user.id)
        assert resolve_customer(db, context, "20", "Synthetic", "1", now) == by_user.id
        assert allowed_units(db, context, by_user.id, frozenset({"2"}), now) == frozenset()
        unit = Unit(
            tenant_id=context.tenant_id, integration_id=integration.id, external_id="2", name="Unit"
        )
        db.add(unit)
        db.flush()
        db.add(
            UnitCustomerAssignment(
                tenant_id=context.tenant_id, unit_id=unit.id, customer_id=by_user.id, valid_from=now
            )
        )
        db.flush()
        assert allowed_units(db, context, by_user.id, frozenset({"2", "3"}), now) == {unit.id}
        assert not allowed_units(db, context, by_account.id, frozenset({"2"}), now)

    engine.dispose()


def test_inventory_uses_only_read_only_operations(caplog) -> None:
    class RecordingClient(FakeWialonClient):
        def __init__(self) -> None:
            super().__init__()
            self.services: list[str] = []

        def login_with_token(self, token: str) -> dict[str, object]:
            self.services.append("token/login")
            return super().login_with_token(token)

        def request(self, svc: str, params: dict[str, object]) -> dict[str, object]:
            self.services.append(svc)
            return super().request(svc, params)

    client = RecordingClient()
    result = read_user_inventory(client, "synthetic-user-token")
    assert result is not None and result.visible_units == {"2"}
    assert client.services == ["token/login", "core/search_items", "core/logout"]
    assert read_user_inventory(client, "synthetic-rejected-token") is None
    assert "synthetic-user-token" not in caplog.text
    assert "synthetic-rejected-token" not in caplog.text


def test_return_page_is_static() -> None:
    page = result_page(True)
    assert page.headers["Content-Security-Policy"].startswith(
        "default-src 'none'; style-src 'unsafe-inline'"
    )
    assert page.headers["Referrer-Policy"] == "no-referrer"
    assert page.headers["Cache-Control"] == "no-store"
    assert b"<script" not in page.body
    assert b"Listo. Ya puedes volver a WhatsApp." in page.body


def test_access_migration_round_trip(clean_db: str) -> None:
    cfg = Config("alembic.ini")
    engine = create_engine(clean_db)
    try:
        command.downgrade(cfg, "64d37c9a5f12")
        assert not inspect(engine).has_table("enlaces_acceso_wialon")
    finally:
        command.upgrade(cfg, "head")
    assert inspect(engine).has_table("enlaces_acceso_wialon")
    assert inspect(engine).has_table("usuarios_acceso_wialon")
    command.check(cfg)
    engine.dispose()


def test_login_url_encodes_provider_parameters() -> None:
    settings = Settings(_env_file=None, WIALON_INGRESS_PUBLIC_URL="https://ingress.invalid")
    url = urlsplit(login_url(settings, "synthetic-nonce"))
    assert (url.scheme, url.hostname, url.path) == ("https", "hosting.wialon.com", "/login.html")
    assert parse_qs(url.query) == {
        "client_id": ["Lockus"],
        "access_type": ["0x100"],
        "activation_time": ["0"],
        "duration": ["600"],
        "flags": ["0x1"],
        "lang": ["es"],
        "response_type": ["hash"],
        "redirect_uri": ["https://ingress.invalid/acceso/wialon/synthetic-nonce/retorno"],
    }


def test_exchange_commits_use_before_provider_call(clean_db: str, monkeypatch, caplog) -> None:
    engine = create_engine(clean_db)
    now = datetime.now(UTC)
    with Session(engine) as db:
        tenant = make_tenant(db)
        state = WhatsAppAccessState(
            tenant_id=tenant.id, phone_e164="+525555555555", expires_at=now + timedelta(hours=1)
        )
        db.add(state)
        db.flush()
        nonce = issue_link(db, state, now)
        assert nonce is not None
        db.commit()

    @contextmanager
    def local_session():
        with Session(engine) as db, db.begin():
            yield db

    class VerifyingClient(FakeWialonClient):
        def login_with_auth_hash(self, token: str) -> dict[str, object]:
            with Session(engine) as db:
                assert not valid_link(db, str(nonce), now)
            return super().login_with_auth_hash(token)

    monkeypatch.setattr(wialon_access_exchange, "session_scope", local_session)
    token = "synthetic-user-hash"
    assert wialon_access_exchange.exchange(nonce, token, VerifyingClient) is False
    with Session(engine) as db:
        assert db.scalar(select(WialonUser.external_id)) == "20"
        for audit in db.scalars(select(AuditLog)):
            assert token not in str(audit.detail)
            assert nonce != audit.entity_id
    assert token not in caplog.text
    engine.dispose()
