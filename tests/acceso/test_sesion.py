"""Session identity, expiry, replacement and revocation during model execution."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from lockus.ai.client import AIResponse, FakeAIClient
from lockus.ai.gateway import answer_inbound
from lockus.db.models.customers import Contact, Customer, CustomerContact
from lockus.db.models.events import OutboundMessage
from lockus.db.models.messaging import Conversation, InboundMessage
from lockus.db.models.queue import InboxEvent
from lockus.db.models.whatsapp_access import WhatsAppAccessState
from lockus.messaging.access import TEXTS
from lockus.messaging.access_sessions import active_session, start_session
from tests.acceso.flow_helpers import (
    PASSWORD,
    USERNAME,
    get_state,
    make_credential,
    menu_body,
    replies,
    send,
)
from tests.support.factories import make_tenant

PHONE = "+525555555582"
OTHER_PHONE = "+525555555583"


def test_administrative_revocation_immediately_restarts_username_prompt(
    access_world,
    db,
    monkeypatch,
):
    now = datetime.now(UTC)
    make_credential(db, access_world, monkeypatch, now=now)
    send(db, access_world, PHONE, f"ACCESO {USERNAME} {PASSWORD}", now=now)
    auth = active_session(db, access_world.tenant.id, PHONE, now)
    assert auth is not None
    assert get_state(db, access_world, PHONE).expires_at == now
    auth.revoked_at = now
    db.flush()
    assert send(db, access_world, PHONE, "Hola", now=now + timedelta(seconds=1)) is None
    assert replies(db, access_world, PHONE)[-1].body_rendered == menu_body()
    assert get_state(db, access_world, PHONE).status == "esperando_opcion"


@pytest.mark.parametrize("end", ["expired", "revoked", "SALIR"])
def test_expiry_revocation_and_logout_require_access_again(access_world, db, end):
    now = datetime.now(UTC)
    auth = start_session(db, access_world.contact, PHONE, now - timedelta(hours=1))
    assert send(db, access_world, PHONE, "Pregunta", now=now) is auth
    if end == "expired":
        auth.expires_at = now
    elif end == "revoked":
        auth.revoked_at = now
    else:
        assert send(db, access_world, PHONE, "SALIR", now=now) is None
        assert auth.revoked_at == now
        assert replies(db, access_world, PHONE)[-1].body_rendered == TEXTS["closed"]
    db.flush()
    later = now + timedelta(minutes=11)
    assert send(db, access_world, PHONE, "Pregunta", now=later) is None
    state = get_state(db, access_world, PHONE)
    assert state.status == "esperando_opcion" and state.candidate_username is None
    assert replies(db, access_world, PHONE)[-1].body_rendered == menu_body()
    assert active_session(db, access_world.tenant.id, PHONE, later) is None


def test_replacement_revokes_same_contact_and_same_number(access_world, db):
    now = datetime.now(UTC)
    first = start_session(db, access_world.contact, PHONE, now)
    moved = start_session(db, access_world.contact, OTHER_PHONE, now + timedelta(seconds=1))
    db.refresh(first)
    assert first.revoked_at == now + timedelta(seconds=1)
    assert active_session(db, access_world.tenant.id, PHONE, now) is None
    other = Contact(tenant_id=access_world.tenant.id, full_name="Other", phone_e164=PHONE)
    db.add(other)
    db.flush()
    replaced = start_session(db, other, OTHER_PHONE, now + timedelta(seconds=2))
    db.refresh(moved)
    assert moved.revoked_at == now + timedelta(seconds=2)
    assert replaced.contact_id == other.id
    assert active_session(db, access_world.tenant.id, OTHER_PHONE, now).id == replaced.id


def test_same_sender_sessions_are_isolated_by_tenant(access_world, db):
    now = datetime.now(UTC)
    first = start_session(db, access_world.contact, PHONE, now)
    tenant = make_tenant(db)
    other = Contact(tenant_id=tenant.id, full_name="Other tenant", phone_e164=PHONE)
    db.add(other)
    db.flush()
    second = start_session(db, other, PHONE, now)
    assert active_session(db, tenant.id, PHONE, now).id == second.id
    assert active_session(db, access_world.tenant.id, PHONE, now).id == first.id
    assert first.revoked_at is None


@pytest.mark.parametrize("revoke_during_ai", [False, True])
def test_gateway_uses_session_destination_and_revalidates_before_enqueue(
    access_world,
    db,
    revoke_during_ai,
):
    now = datetime.now(UTC)
    auth = start_session(db, access_world.contact, PHONE, now)
    customer = Customer(tenant_id=access_world.tenant.id, name="Synthetic customer")
    conversation = Conversation(
        tenant_id=access_world.tenant.id,
        contact_id=access_world.contact.id,
        status="open",
        window_expires_at=now + timedelta(hours=1),
    )
    db.add_all([customer, conversation])
    db.flush()
    db.add(
        CustomerContact(
            tenant_id=access_world.tenant.id,
            contact_id=access_world.contact.id,
            customer_id=customer.id,
        )
    )
    inbound = InboundMessage(
        tenant_id=access_world.tenant.id,
        contact_id=access_world.contact.id,
        conversation_id=conversation.id,
        wamid="synthetic-session-gateway",
        msg_type="text",
        body="Hola",
        received_at=now,
    )
    db.add(inbound)
    db.commit()

    class RevokingClient(FakeAIClient):
        def respond(self, items):
            if revoke_during_ai:
                auth.revoked_at = datetime.now(UTC)
                db.commit()
            return super().respond(items)

    fake = RevokingClient([AIResponse(text="Respuesta sintética")])
    assert answer_inbound(db, inbound, client=fake) == "Respuesta sintética"
    assert len(fake.inputs) == 1
    db.expire_all()
    outgoing = list(db.scalars(select(OutboundMessage)))
    if revoke_during_ai:
        assert outgoing == []
    else:
        assert len(outgoing) == 1
        assert outgoing[0].destination_phone_e164 == PHONE
        assert outgoing[0].destination_phone_e164 != access_world.contact.phone_e164
        assert outgoing[0].contact_id == access_world.contact.id


@pytest.mark.asyncio
async def test_internal_sweep_purges_sender_after_twenty_four_hours_and_keeps_dedupe(
    access_world,
    db,
):
    from lockus.queue.inbox import enqueue
    from lockus.services.app_factory import create_app
    from tests.support.client import make_client

    now = datetime.now(UTC)
    send(db, access_world, PHONE, "Hola", now=now)
    send(db, access_world, OTHER_PHONE, "Hola", now=now)
    old = get_state(db, access_world, PHONE)
    fresh = get_state(db, access_world, OTHER_PHONE)
    old.last_message_at = now - timedelta(hours=24, minutes=1)
    fresh.last_message_at = now - timedelta(hours=23, minutes=59)
    old_id, fresh_id = old.id, fresh.id
    event_id = enqueue(
        db,
        InboxEvent,
        tenant_id=access_world.tenant.id,
        source="meta",
        dedupe_key="meta:messages:synthetic-seven-day-dedupe",
        payload={"kind": "messages", "item": "***"},
        status="processed",
        received_at=now - timedelta(days=6),
    )
    db.commit()
    async with make_client(create_app("messaging-worker")) as client:
        assert (await client.post("/internal/sweeps/purge-whatsapp-access")).status_code == 401
        headers = {"X-Internal-Token": "test-internal-token"}
        response = await client.post("/internal/sweeps/purge-whatsapp-access", headers=headers)
        assert response.status_code == 200 and response.json() == {"purged": 1}
        assert (
            await client.post(
                "/internal/sweeps/purge-whatsapp-access",
                headers=headers,
            )
        ).json() == {"purged": 0}
    db.expire_all()
    assert db.get(WhatsAppAccessState, old_id) is None
    assert db.get(WhatsAppAccessState, fresh_id) is not None
    saved = db.get(InboxEvent, event_id)
    assert saved is not None and saved.payload == {"kind": "messages", "item": "***"}
    assert (
        enqueue(
            db,
            InboxEvent,
            tenant_id=access_world.tenant.id,
            source="meta",
            dedupe_key="meta:messages:synthetic-seven-day-dedupe",
            payload={"kind": "messages", "item": "new-attempt"},
        )
        == event_id
    )
