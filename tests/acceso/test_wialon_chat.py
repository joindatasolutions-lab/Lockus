"""Exercise inbound WhatsApp, public access, scoped tools and delivery with fakes."""

import json
from datetime import UTC, datetime, timedelta
from urllib.parse import quote, urlencode, urlsplit

import pytest
from sqlalchemy import select

from lockus.ai.authorize import authorize_unit_access
from lockus.ai.client import AIResponse, FakeAIClient, ToolCall
from lockus.ai.gateway import answer_inbound
from lockus.core.config import get_settings
from lockus.db.models.customers import ConsentRecord, Contact, Customer, UnitCustomerAssignment
from lockus.db.models.events import OutboundMessage
from lockus.db.models.queue import OutboxEvent
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.db.models.wialon import Unit, WialonAccount, WialonIntegration
from lockus.db.models.wialon_access import WialonAccessLink, WialonUser
from lockus.integrations.wialon.fake import FakeWialonClient
from lockus.messaging.access_menu import after_login_text
from lockus.messaging.access_replies import TEXTS
from lockus.messaging.fake import FakeWhatsAppProvider
from lockus.messaging.inbound import process_meta
from lockus.messaging.worker import process_send
from lockus.queue.inbox import HANDLERS, drain_batch
from lockus.queue.pubsub import get_publisher
from lockus.services import wialon_access_return
from lockus.services.ingress import app
from tests.acceso.flow_helpers import replies
from tests.acceso.test_flujo_acceso import PHONE, assert_no_secret, incoming
from tests.support.client import make_client

HASH = "synthetic-user-hash"


def _inventory(db, tenant_id):
    integration = WialonIntegration(
        tenant_id=tenant_id,
        name="Synthetic",
        base_url="https://fake.invalid",
        secret_ref="SYNTHETIC_TOKEN",
        webhook_secret_ref="SYNTHETIC_WEBHOOK",
    )
    customer = Customer(tenant_id=tenant_id, name="Flota")
    db.add_all([integration, customer])
    db.flush()
    db.add(
        WialonAccount(
            tenant_id=tenant_id,
            integration_id=integration.id,
            external_id="1",
            customer_id=customer.id,
        )
    )
    visible, hidden = [
        Unit(
            tenant_id=tenant_id,
            integration_id=integration.id,
            external_id=external_id,
            name=f"Unit {external_id}",
        )
        for external_id in ("2", "3")
    ]
    db.add_all([visible, hidden])
    db.flush()
    assignments = [
        UnitCustomerAssignment(
            tenant_id=tenant_id,
            unit_id=unit.id,
            customer_id=customer.id,
            valid_from=datetime.now(UTC) - timedelta(minutes=1),
        )
        for unit in (visible, hidden)
    ]
    db.add_all(assignments)
    return visible, hidden, assignments[0]


def _link(db, world, monkeypatch, command="ENTRAR"):
    monkeypatch.setattr(get_settings(), "WIALON_INGRESS_PUBLIC_URL", "https://ingress.invalid")
    incoming(db, world, command)
    body = replies(db, world, PHONE)[-1].body_rendered
    return urlsplit(next(line for line in body.splitlines() if line.startswith("https://"))).path


@pytest.mark.parametrize(
    ("parameter", "existing", "empty"),
    [
        ("access_hash", False, False),
        ("authHash", False, False),
        ("auth_hash", True, False),
        ("access_token", True, False),
        ("access_token", True, True),
    ],
)
async def test_wialon_login_and_baja(
    db, access_world, monkeypatch, caplog, capsys, parameter, existing, empty
):
    world = access_world
    world.tenant.test_mode = False
    visible, hidden, assignment = _inventory(db, world.tenant.id)
    contact = Contact(tenant_id=world.tenant.id, phone_e164=PHONE, full_name="Existing")
    if existing:
        if empty:
            contact.status = "blocked"
        db.add(contact)
        db.flush()
        existing_id = contact.id
    db.commit()
    command = "1" if parameter == "access_hash" else "ACCESO" if existing else "ENTRAR"
    if command == "1":
        _link(db, world, monkeypatch, "ENTRAR")
    path = _link(db, world, monkeypatch, command)
    if command == "1":
        incoming(db, world, "Hola")
        _link(db, world, monkeypatch, "3")
    if empty:

        class EmptyInventory(FakeWialonClient):
            def request(self, svc, params):
                if svc == "core/search_items":
                    return {"items": []}
                return super().request(svc, params)

        monkeypatch.setattr(wialon_access_return, "_client", EmptyInventory)
    async with make_client(app) as client:
        preview = await client.get(path, follow_redirects=False)
        assert preview.status_code == 302
        assert preview.headers["cache-control"] == "no-store"
        assert preview.headers["referrer-policy"] == "no-referrer"
        assert all(link.used_at is None for link in db.scalars(select(WialonAccessLink)))
        params = {parameter: HASH}
        if parameter == "authHash":
            params["auth_hash"] = "synthetic-rejected-hash"
            params["access_token"] = "synthetic-unused-token"
        credential = HASH
        if parameter == "access_hash":
            credential = "0123456789abcdef" * 2
            params = {
                "lang": "es",
                "success_uri": f"https://ingress.invalid{path}/retorno",
                "wialon_sdk_url": "https://hst-api.wialon.com",
                "access_hash": credential,
                "user_name": "LOCKUS DESARROLLO",
                "svc_error": "0",
            }

            class CallbackClient(FakeWialonClient):
                def login_with_auth_hash(self, auth_hash):
                    assert auth_hash == credential
                    return super().login_with_auth_hash(HASH)

            def configured_client(base_url, token):
                assert base_url == "https://configured.invalid"
                assert token == ""
                return CallbackClient()

            with monkeypatch.context() as patch:
                patch.setattr(get_settings(), "WIALON_MODE", "live")
                patch.setattr(get_settings(), "WIALON_BASE_URL", "https://configured.invalid")
                patch.setattr(wialon_access_return, "HttpWialonClient", configured_client)
                query = urlencode(params, quote_via=quote)
                response = await client.get(f"{path}/retorno?{query}")
        else:
            response = await client.get(f"{path}/retorno", params=params)
        assert "Listo. Ya puedes volver a WhatsApp." in response.text
        assert response.headers["content-security-policy"].startswith("default-src 'none'")
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["cache-control"] == "no-store"
        repeat = await client.get(f"{path}/retorno", params={parameter: HASH})
        assert repeat.text == response.text
    db.expire_all()
    access = db.scalar(select(WhatsAppSession))
    contact = db.scalar(select(Contact).where(Contact.phone_e164 == PHONE))
    assert access.method == "wialon" and access.contact_id == contact.id
    option_key = "plataforma" if command == "1" else "flotilla"
    assert replies(db, world, PHONE)[-1].body_rendered.endswith(after_login_text(option_key))
    assert contact.full_name == ("Existing" if existing else "Synthetic user")
    if existing:
        assert contact.id == existing_id
    consent = db.scalar(select(ConsentRecord).where(ConsentRecord.contact_id == contact.id))
    assert (consent.decision, consent.source) == ("opt_in", "wialon_login")
    assert json.loads(consent.evidence) == {
        "wialon_user_id": "20",
        "access_link_id": str(
            db.scalar(select(WialonAccessLink.id).where(WialonAccessLink.used_at.is_not(None)))
        ),
    }
    assert authorize_unit_access(db, contact, visible, access=access) is (not empty)
    assert not authorize_unit_access(db, contact, hidden, access=access)

    provider = FakeWhatsAppProvider()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda _: provider)
    monkeypatch.setitem(HANDLERS, "send_message", process_send)
    initial = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("units", "list_my_units", {})]),
            AIResponse(text="Entregado"),
        ]
    )
    later = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("units", "list_my_units", {})]),
            AIResponse(text="Bloqueado"),
        ]
    )
    clients = iter([initial, later])
    monkeypatch.setattr(
        "lockus.messaging.inbound.answer_inbound",
        lambda session, message: answer_inbound(session, message, client=next(clients)),
    )
    incoming(db, world, "Primera pregunta")
    drain_batch(OutboxEvent, get_publisher())
    assert {"to": PHONE, "body": "Entregado"} in provider.sent
    expected_units = [] if empty else [{"unit_ref": "U1", "name": visible.name}]
    listed = json.loads(initial.inputs[1][-1]["output"])
    assert listed["units"] == expected_units
    if empty:
        assert listed["notice"] == "Tu usuario de Wialon no tiene unidades visibles."
    assignment.valid_to = datetime.now(UTC)
    db.commit()
    assert authorize_unit_access(db, contact, visible, access=access) is (not empty)
    incoming(db, world, "Segunda pregunta")
    assert json.loads(later.inputs[1][-1]["output"])["units"] == expected_units
    withdrawal = incoming(db, world, "bAjA", wamid="synthetic-baja")
    process_meta(withdrawal)
    drain_batch(OutboxEvent, get_publisher())
    db.expire_all()
    assert access.revoked_at is not None
    withdrawals = db.scalars(
        select(ConsentRecord).where(
            ConsentRecord.contact_id == contact.id, ConsentRecord.decision == "opt_out"
        )
    ).all()
    assert len(withdrawals) == 1 and withdrawals[0].source == "whatsapp_reply"
    assert provider.sent.count({"to": PHONE, "body": TEXTS["unsubscribe"]}) == 1
    assert not any(item["body"] == "Bloqueado" for item in provider.sent)
    blocked = db.scalar(select(OutboundMessage).where(OutboundMessage.body_rendered == "Bloqueado"))
    assert blocked.failure_code == "consent_revoked"
    output = capsys.readouterr()
    for secret in (credential, HASH, "synthetic-unused-token"):
        assert_no_secret(db, secret)
        assert secret not in caplog.text + output.out + output.err


@pytest.mark.parametrize(
    "problem", ["svc_error", "missing_hash", "expired", "unknown", "provider", "unmapped"]
)
async def test_wialon_callback_rejected(db, access_world, monkeypatch, problem):
    path = _link(db, access_world, monkeypatch, "2")
    link = db.scalar(select(WialonAccessLink))
    assert link is not None
    params = {"authHash": HASH, "auth_hash": "synthetic-other-hash"}
    if problem == "svc_error":
        params["svc_error"] = "1"
    if problem == "missing_hash":
        params = {"svc_error": "0"}
    if problem == "expired":
        link.expires_at = link.created_at + timedelta(microseconds=1)
    if problem == "unknown":
        path = "/acceso/wialon/unknown"
    if problem == "provider":
        params["access_hash"] = "synthetic-rejected-hash"
    db.commit()
    async with make_client(app) as client:
        response = await client.get(f"{path}/retorno", params=params)
        if problem not in {"expired", "unknown"}:
            repeat = await client.get(f"{path}/retorno", params=params)
            assert repeat.text == response.text
    assert "No pudimos completar el acceso" in response.text
    db.expire_all()
    consumed = problem not in {"expired", "unknown"}
    assert (link.used_at is not None) == consumed
    assert db.scalar(select(WhatsAppSession)) is None
    assert db.scalar(select(WialonUser)) is None
    if consumed:
        assert replies(db, access_world, PHONE)[-1].body_rendered == TEXTS["wialon_failure"]
