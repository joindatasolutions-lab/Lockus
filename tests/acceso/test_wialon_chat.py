"""Exercise inbound WhatsApp, public access, scoped tools and delivery with fakes."""

import json
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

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
from lockus.messaging.access_replies import TEXTS
from lockus.messaging.fake import FakeWhatsAppProvider
from lockus.messaging.inbound import process_meta
from lockus.messaging.worker import process_send
from lockus.queue.inbox import HANDLERS, drain_batch
from lockus.queue.pubsub import get_publisher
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
    return urlsplit(replies(db, world, PHONE)[-1].body_rendered.splitlines()[-1]).path


@pytest.mark.parametrize(
    ("parameter", "existing"), [("authHash", False), ("auth_hash", True), ("access_token", True)]
)
async def test_wialon_login_and_baja(
    db, access_world, monkeypatch, caplog, capsys, parameter, existing
):
    world = access_world
    world.tenant.test_mode = False
    visible, hidden, assignment = _inventory(db, world.tenant.id)
    contact = Contact(tenant_id=world.tenant.id, phone_e164=PHONE, full_name="Existing")
    if existing:
        db.add(contact)
        db.flush()
        existing_id = contact.id
    db.commit()
    path = _link(db, world, monkeypatch, "ACCESO" if existing else "ENTRAR")
    async with make_client(app) as client:
        preview = await client.get(path, follow_redirects=False)
        assert preview.status_code == 302
        assert preview.headers["cache-control"] == "no-store"
        assert preview.headers["referrer-policy"] == "no-referrer"
        assert db.scalar(select(WialonAccessLink)).used_at is None
        params = {parameter: HASH}
        if parameter == "authHash":
            params["auth_hash"] = "synthetic-rejected-hash"
            params["access_token"] = "synthetic-unused-token"
        response = await client.get(f"{path}/retorno", params=params)
        assert "Listo. Ya puedes volver a WhatsApp." in response.text
        assert response.headers["content-security-policy"].startswith("default-src 'none'")
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["cache-control"] == "no-store"
        repeat = await client.get(f"{path}/retorno", params={parameter: HASH})
        assert "No pudimos completar" in repeat.text
    db.expire_all()
    access = db.scalar(select(WhatsAppSession))
    contact = db.scalar(select(Contact).where(Contact.phone_e164 == PHONE))
    assert access.method == "wialon" and access.contact_id == contact.id
    assert contact.full_name == ("Existing" if existing else "Synthetic user")
    if existing:
        assert contact.id == existing_id
    consent = db.scalar(select(ConsentRecord).where(ConsentRecord.contact_id == contact.id))
    assert (consent.decision, consent.source) == ("opt_in", "wialon_login")
    assert json.loads(consent.evidence) == {
        "wialon_user_id": "20",
        "access_link_id": str(db.scalar(select(WialonAccessLink.id))),
    }
    assert authorize_unit_access(db, contact, visible, access=access)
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
    assert json.loads(initial.inputs[1][-1]["output"])["units"] == [
        {"unit_ref": "U1", "name": visible.name}
    ]
    assignment.valid_to = datetime.now(UTC)
    db.commit()
    assert not authorize_unit_access(db, contact, visible, access=access)
    incoming(db, world, "Segunda pregunta")
    assert json.loads(later.inputs[1][-1]["output"])["units"] == []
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
    for credential in (HASH, "synthetic-unused-token"):
        assert_no_secret(db, credential)
        assert credential not in caplog.text + output.out + output.err


@pytest.mark.parametrize("problem", ["svc_error", "expired", "unknown", "provider", "unmapped"])
async def test_wialon_callback_rejected(db, access_world, monkeypatch, problem):
    path = _link(db, access_world, monkeypatch, "4")
    link = db.scalar(select(WialonAccessLink))
    assert link is not None
    params = {"authHash": HASH, "auth_hash": "synthetic-other-hash"}
    if problem == "svc_error":
        params["svc_error"] = "1"
    if problem == "expired":
        link.expires_at = link.created_at + timedelta(microseconds=1)
    if problem == "unknown":
        path = "/acceso/wialon/unknown"
    if problem == "provider":
        params["authHash"] = "synthetic-rejected-hash"
    db.commit()
    async with make_client(app) as client:
        response = await client.get(f"{path}/retorno", params=params)
    assert "No pudimos completar el acceso" in response.text
    db.expire_all()
    consumed = problem not in {"expired", "unknown"}
    assert (link.used_at is not None) == consumed
    assert db.scalar(select(WhatsAppSession)) is None
    assert (db.scalar(select(WialonUser)) is not None) == (problem == "unmapped")
    if consumed:
        assert replies(db, access_world, PHONE)[-1].body_rendered == TEXTS["wialon_failure"]
