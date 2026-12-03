"""Exercise Wialon access components with synthetic data and a local database."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier, Event
from time import monotonic, sleep
from urllib.parse import parse_qs, urlsplit

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from lockus.ai.authorize import authorize_unit_access
from lockus.core.config import Settings
from lockus.db.models.core import AuditLog
from lockus.db.models.customers import Contact, Customer
from lockus.db.models.events import OutboundMessage
from lockus.db.models.whatsapp_access import WhatsAppAccessState, WhatsAppSession
from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration
from lockus.db.models.wialon_access import WialonAccessLink, WialonUser
from lockus.integrations.wialon.fake import FakeWialonClient
from lockus.integrations.wialon.user_inventory import read_user_inventory
from lockus.messaging import wialon_access_exchange
from lockus.messaging.wialon_access_links import consume_link, issue_link, login_url, valid_link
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
        ]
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


@pytest.fixture
def wialon_db(clean_db: str) -> Iterator[Session]:
    engine = create_engine(clean_db)
    with Session(engine, expire_on_commit=False) as db:
        yield db
    engine.dispose()


def test_concurrent_exchange_and_replay(wialon_db: Session, monkeypatch, caplog) -> None:
    now = datetime.now(UTC)
    db = wialon_db
    tenant, other_tenant = make_tenant(db), make_tenant(db)
    tenant_id = tenant.id
    integrations = [
        WialonIntegration(
            tenant_id=t.id,
            name="Synthetic",
            base_url="https://fake.invalid",
            secret_ref="TEST_TOKEN",
            webhook_secret_ref="TEST_WEBHOOK",
        )
        for t in (tenant, other_tenant)
    ]
    phones = [f"+52555555555{i}" for i in range(4)]
    states = [
        WhatsAppAccessState(
            tenant_id=tenant_id,
            phone_e164=phone,
            last_message_at=now,
            expires_at=now + timedelta(minutes=10),
        )
        for phone in phones
    ]
    db.add_all([*integrations, *states])
    db.flush()
    nonces = [issue_link(db, state, now) for state in states]
    own, other = integrations
    visible, foreign = [
        Unit(tenant_id=i.tenant_id, integration_id=i.id, external_id="2", name=i.name)
        for i in (own, other)
    ]
    override = Customer(tenant_id=tenant_id, name="Explicit")
    db.add_all([visible, foreign, override])
    db.flush()
    db.add(
        WialonUser(
            tenant_id=tenant_id,
            external_id="22",
            name="Explicit user",
            account_external_id="1",
            customer_id=override.id,
        )
    )
    db.commit()

    concurrent_login = Barrier(2)
    replay_started = Event()
    replay_result = wialon_access_exchange.replay_result

    def observe_replay(nonce: str) -> bool | None:
        replay_started.set()
        return replay_result(nonce)

    monkeypatch.setattr(wialon_access_exchange, "replay_result", observe_replay)

    class Client(FakeWialonClient):
        def __init__(self, identifier: int):
            super().__init__()
            self.identifier = identifier

        def login_with_auth_hash(self, token: str) -> dict[str, object]:
            if self.identifier < 22:
                concurrent_login.wait(timeout=10)
                assert replay_started.wait(timeout=10)
            return {"user": {"id": self.identifier, "nm": f"User {self.identifier}", "bact": 1}}

        def request(self, svc: str, params: dict[str, object]) -> dict[str, object]:
            if svc == "core/search_item":
                assert params == {"id": 1, "flags": 1}
                return {"item": {"id": 1, "nm": "Account"}}
            if svc == "core/search_items":
                return {"items": [] if self.identifier == 23 else [{"id": 2}, {"id": 99}]}
            return super().request(svc, params)

    token = "synthetic-hash"

    def redeem(index: int) -> bool | None:
        return wialon_access_exchange.exchange(nonces[index], token, lambda: Client(index + 20))

    def forbidden_provider():
        pytest.fail("El retorno repetido no debe llamar a Wialon")

    def wait_for_claim() -> None:
        deadline = monotonic() + 10
        while valid_link(db, nonces[0], now):
            assert monotonic() < deadline
            sleep(0.01)

    # Start the replay while the first caller is still in Wialon.
    with ThreadPoolExecutor(max_workers=3) as pool:
        first, second = pool.submit(redeem, 0), pool.submit(redeem, 1)
        wait_for_claim()
        replay = pool.submit(wialon_access_exchange.exchange, nonces[0], token, forbidden_provider)
        assert first.result(timeout=15) is True
        assert second.result(timeout=15) is True
        assert replay.result(timeout=15) is True

    assert redeem(2) is True
    assert redeem(3) is True
    db.expire_all()
    accounts = db.scalars(select(WialonAccount)).all()
    customers = {c.name: c.id for c in db.scalars(select(Customer))}
    assert set(customers) == {"Explicit", "Account"}
    assert len(accounts) == 1 and accounts[0].customer_id == customers["Account"]
    assert accounts[0].name == "Account"
    accesses = {a.phone_e164: a for a in db.scalars(select(WhatsAppSession))}
    assert [accesses[p].customer_id for p in phones] == [
        customers["Account"],
        customers["Account"],
        customers["Explicit"],
        customers["Account"],
    ]
    assert accesses[phones[3]].visible_wialon_units == []
    contact = db.scalar(select(Contact).where(Contact.phone_e164 == phones[0]))
    assert contact is not None
    assert authorize_unit_access(db, contact, visible, access=accesses[phones[0]])
    assert not authorize_unit_access(db, contact, foreign, access=accesses[phones[0]])
    assert db.scalars(select(WialonAccessLink.result)).all() == ["exito"] * len(nonces)
    assert len(db.scalars(select(OutboundMessage)).all()) == len(nonces)
    audits = db.scalars(select(AuditLog)).all()
    assert sum(a.action == "wialon_access.customer_provisioned" for a in audits) == 1
    assert sum(a.action == "wialon_access.resolved" for a in audits) == len(nonces)
    assert sum(a.action == "wialon_access.used" for a in audits) == len(nonces)
    assert all(a.action != "wialon_access.rejected" for a in audits)
    for secret in [token, *nonces, *phones]:
        assert secret not in caplog.text
        assert all(secret not in str(a.detail) and secret != a.entity_id for a in audits)
