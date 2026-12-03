"""Exercise Wialon access components with synthetic data and a local database."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from lockus.ai.authorize import authorize_unit_access
from lockus.core.config import Settings
from lockus.db.models.core import AuditLog
from lockus.db.models.customers import Contact, Customer, UnitCustomerAssignment
from lockus.db.models.events import OutboundMessage
from lockus.db.models.whatsapp_access import WhatsAppAccessState, WhatsAppSession
from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration
from lockus.db.models.wialon_access import WialonUser
from lockus.domain.wialon_users import allowed_units, associate, resolve_customer
from lockus.integrations.wialon.fake import FakeWialonClient
from lockus.integrations.wialon.user_inventory import read_user_inventory
from lockus.messaging import wialon_access_exchange
from lockus.messaging.access_replies import TEXTS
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
        assert all(row.entity_id not in {first, second} for row in audit)
        assert [row.detail for row in audit if row.action.endswith(".rejected")] == [
            {"reason": "enlace_invalido"},
            {"reason": "enlace_invalido"},
        ]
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
        pending = WialonUser(
            tenant_id=context.tenant_id, external_id="20", name="Synthetic", account_external_id="1"
        )
        db.add(pending)
        assert resolve_customer(db, pending, frozenset(), now) == (None, "sin_unidades_asignadas")
        db.add(
            WialonAccount(
                tenant_id=context.tenant_id,
                integration_id=integration.id,
                external_id="1",
                customer_id=by_account.id,
            )
        )
        db.flush()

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
        assert resolve_customer(db, pending, frozenset({"2"}), now) == (by_account.id, "cuenta")
        associate(db, context, pending.id, by_account.id)
        assert resolve_customer(db, pending, frozenset({"2"}), now) == (by_account.id, "usuario")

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


@pytest.mark.parametrize(
    ("assignments", "expected_detail"),
    [
        ((), {"reason": "sin_unidades_asignadas"}),
        (("active",), {"resolved_by": "unidades", "unit_count": 1}),
        (("active", "active"), {"reason": "varios_clientes"}),
        (("expired", "inactive"), {"reason": "sin_unidades_asignadas"}),
        (("future", "inactive"), {"reason": "sin_unidades_asignadas"}),
        (("explicit", "active"), {"resolved_by": "usuario", "unit_count": 1}),
        (("explicit", "expired"), {"resolved_by": "usuario", "unit_count": 1}),
        (("explicit_empty", "active"), {"reason": "sin_unidades"}),
        (("provider_error",), {"reason": "wialon_error"}),
    ],
)
def test_exchange_commits_use_before_provider_call(
    clean_db: str, monkeypatch, caplog, assignments, expected_detail
) -> None:
    engine = create_engine(clean_db)
    now = datetime.now(UTC)
    with Session(engine) as db:
        tenant = make_tenant(db)
        state = WhatsAppAccessState(
            tenant_id=tenant.id,
            phone_e164="+525555555555",
            expires_at=now + timedelta(hours=1),
            last_message_at=now,
        )
        db.add(state)
        db.flush()
        integration = WialonIntegration(
            tenant_id=tenant.id,
            name="Synthetic",
            base_url="https://fake.invalid",
            secret_ref="TEST_TOKEN",
            webhook_secret_ref="TEST_WEBHOOK",
        )
        db.add(integration)
        db.flush()
        for index, kind in enumerate(assignments):
            customer = Customer(
                tenant_id=tenant.id,
                name=f"Customer {index}",
                status="inactive" if kind == "inactive" else "active",
            )
            unit = Unit(
                tenant_id=tenant.id,
                integration_id=integration.id,
                external_id=str(index + 2),
                name=f"Unit {index}",
            )
            db.add_all([customer, unit])
            db.flush()
            if kind.startswith("explicit"):
                db.add(
                    WialonUser(
                        tenant_id=tenant.id,
                        external_id="20",
                        name="Old name",
                        account_external_id="old-account",
                        customer_id=customer.id,
                    )
                )
            if kind not in {"explicit_empty", "provider_error"}:
                db.add(
                    UnitCustomerAssignment(
                        tenant_id=tenant.id,
                        unit_id=unit.id,
                        customer_id=customer.id,
                        valid_from=now + timedelta(hours=1)
                        if kind == "future"
                        else now - timedelta(hours=1),
                        valid_to=now - timedelta(minutes=1) if kind == "expired" else None,
                    )
                )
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
            if assignments == ("provider_error",):
                raise RuntimeError(token)
            return super().login_with_auth_hash(token)

        def request(self, svc: str, params: dict[str, object]) -> dict[str, object]:
            if svc == "core/search_items":
                return {"items": [{"id": 2}, {"id": 3}, {"id": 99}]}
            return super().request(svc, params)

    monkeypatch.setattr(wialon_access_exchange, "session_scope", local_session)
    token = "synthetic-user-hash"
    success = "resolved_by" in expected_detail
    assert wialon_access_exchange.exchange(nonce, token, VerifyingClient) is success
    with Session(engine) as db:
        user = db.scalar(select(WialonUser))
        if assignments == ("provider_error",):
            assert user is None
        else:
            assert user is not None and user.external_id == "20"
            assert user.last_rejection_reason == expected_detail.get("reason")
            assert (user.customer_id is not None) == any(
                k.startswith("explicit") for k in assignments
            )
            assert user.name != "Old name" and user.account_external_id == "1"
        outcome = "resolved" if success else "rejected"
        assert (
            db.scalar(select(AuditLog.detail).where(AuditLog.action == f"wialon_access.{outcome}"))
            == expected_detail
        )
        for audit in db.scalars(select(AuditLog)):
            assert all(
                secret not in str(audit.detail) for secret in (token, nonce, "+525555555555")
            )
            assert nonce != audit.entity_id
        access = db.scalar(select(WhatsAppSession))
        if success:
            contact = db.scalar(select(Contact))
            unit = db.scalar(select(Unit).where(Unit.external_id == "2"))
            assert contact is not None and unit is not None and access is not None
            assert authorize_unit_access(db, contact, unit, access=access)
            assignment = db.scalar(
                select(UnitCustomerAssignment).where(UnitCustomerAssignment.unit_id == unit.id)
            )
            assert assignment is not None
            assignment.valid_to = datetime.now(UTC)
            assert not authorize_unit_access(db, contact, unit, access=access)
        else:
            assert access is None
            assert db.scalar(select(OutboundMessage.body_rendered)) == TEXTS["wialon_failure"]
    assert token not in caplog.text
    engine.dispose()
