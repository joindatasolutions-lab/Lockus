"""El destino efectivo gobierna la allowlist, la ventana y el envio con fake."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.core.logging import mask_phone
from lockus.db.models.capture import TestNumber as AllowedNumber
from lockus.db.models.events import MessageTemplate, OutboundMessage
from lockus.db.models.finops import UsageEvent
from lockus.db.models.messaging import Conversation
from lockus.db.models.queue import OutboxEvent
from lockus.db.models.whatsapp_access import WhatsAppAccessState, WhatsAppSession
from lockus.messaging.fake import FakeWhatsAppProvider
from lockus.messaging.queries import messages
from lockus.queue.inbox import drain_batch
from lockus.queue.pubsub import get_publisher
from lockus.services.messaging_worker import app  # noqa: F401
from tests.acceso.conftest import AccessWorld

SENDER = "+5215599990001"
PROMPT = "Para continuar con la conversacion, escribe tu usuario."


@pytest.mark.parametrize("viewer", [False, True])
def test_message_history_shows_effective_destination(db, access_world, viewer):
    message = auth_message(access_world)
    message.authentication = False
    message.contact_id = access_world.contact.id
    db.add(message)
    db.flush()
    result = messages(db, access_world.tenant.id, None, 10, viewer)
    assert result["items"][0]["phone_e164"] == (mask_phone(SENDER) if viewer else SENDER)


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> FakeWhatsAppProvider:
    fake = FakeWhatsAppProvider()
    monkeypatch.setattr("lockus.messaging.worker.configured_provider", lambda _: fake)
    return fake


def queue(db: Session, message: OutboundMessage) -> None:
    db.add(message)
    db.flush()
    db.add(
        OutboxEvent(
            tenant_id=message.tenant_id,
            kind="send_message",
            dedupe_key=f"synthetic:{uuid.uuid7()}",
            payload={"outbound_message_id": str(message.id)},
        )
    )
    db.commit()
    drain_batch(OutboxEvent, get_publisher())
    db.expire_all()


def auth_message(world: AccessWorld) -> OutboundMessage:
    return OutboundMessage(
        tenant_id=world.tenant.id,
        destination_phone_e164=SENDER,
        authentication=True,
        kind="text",
        category="service",
        body_rendered=PROMPT,
        status="queued",
        params=[],
    )


def sender_activity(db: Session, world: AccessWorld, at: datetime) -> None:
    db.add(
        WhatsAppAccessState(
            tenant_id=world.tenant.id,
            phone_e164=SENDER,
            expires_at=datetime.now(UTC) + timedelta(minutes=10),
            last_message_at=at,
        )
    )


@pytest.mark.parametrize("allowed", [False, True])
def test_authentication_prompt_uses_sender_allowlist_without_contact(
    db: Session, access_world: AccessWorld, provider: FakeWhatsAppProvider, allowed: bool
) -> None:
    world = access_world
    world.tenant.test_mode = True
    sender_activity(db, world, datetime.now(UTC) - timedelta(seconds=1))
    # El numero registrado no autoriza al numero desde el que se pide acceso.
    db.add(AllowedNumber(tenant_id=world.tenant.id, phone_e164=world.contact.phone_e164))
    if allowed:
        db.add(AllowedNumber(tenant_id=world.tenant.id, phone_e164=SENDER))
    message = auth_message(world)
    queue(db, message)
    assert message.contact_id is None
    assert message.status == ("sent" if allowed else "failed")
    if allowed:
        assert provider.sent == [{"to": SENDER, "body": PROMPT}]
        assert db.scalar(select(UsageEvent.id).where(UsageEvent.source_id == message.id))
    else:
        assert message.failure_code == "test_number_not_allowed"
        assert not provider.sent


@pytest.mark.parametrize("activity", ["missing", "old", "future"])
def test_authentication_needs_own_recent_inbound_activity(
    db: Session, access_world: AccessWorld, provider: FakeWhatsAppProvider, activity: str
) -> None:
    world = access_world
    world.tenant.test_mode = False
    if activity != "missing":
        offset = timedelta(hours=-25) if activity == "old" else timedelta(hours=1)
        sender_activity(db, world, datetime.now(UTC) + offset)
    message = auth_message(world)
    queue(db, message)
    assert (message.status, message.failure_code) == ("failed", "window_closed")
    assert not provider.sent


@pytest.mark.parametrize("authentication", [False, True])
def test_only_authentication_flag_allows_no_consent(
    db: Session,
    access_world: AccessWorld,
    provider: FakeWhatsAppProvider,
    authentication: bool,
) -> None:
    world = access_world
    world.tenant.test_mode = False
    sender_activity(db, world, datetime.now(UTC) - timedelta(seconds=1))
    message = auth_message(world)
    message.authentication = authentication
    queue(db, message)
    assert message.status == ("sent" if authentication else "failed")
    assert len(provider.sent) == int(authentication)


@pytest.mark.parametrize(("kind", "category"), [("template", "service"), ("text", "utility")])
def test_authentication_exception_is_only_service_text(
    db: Session,
    access_world: AccessWorld,
    provider: FakeWhatsAppProvider,
    kind: str,
    category: str,
) -> None:
    world = access_world
    world.tenant.test_mode = False
    sender_activity(db, world, datetime.now(UTC) - timedelta(seconds=1))
    message = auth_message(world)
    message.kind, message.category = kind, category
    queue(db, message)
    assert (message.status, message.failure_code) == ("failed", "window_closed")
    assert not provider.sent


@pytest.mark.parametrize("active", [False, True])
def test_agent_destination_requires_bound_session_and_uses_its_allowlist(
    db: Session,
    access_world: AccessWorld,
    provider: FakeWhatsAppProvider,
    active: bool,
) -> None:
    world = access_world
    world.tenant.test_mode = True
    now = datetime.now(UTC)
    conversation = Conversation(
        tenant_id=world.tenant.id,
        contact_id=world.contact.id,
        window_expires_at=now + timedelta(hours=1),
    )
    db.add_all(
        [
            conversation,
            AllowedNumber(tenant_id=world.tenant.id, phone_e164=SENDER),
            WhatsAppSession(
                tenant_id=world.tenant.id,
                contact_id=world.contact.id,
                phone_e164=SENDER,
                started_at=now - timedelta(minutes=1),
                expires_at=now + timedelta(hours=1),
                revoked_at=None if active else now,
            ),
        ]
    )
    db.flush()
    message = auth_message(world)
    message.authentication = False
    message.contact_id = world.contact.id
    message.conversation_id = conversation.id
    queue(db, message)
    assert message.status == ("sent" if active else "failed")
    if active:
        assert provider.sent[0]["to"] == SENDER
    else:
        assert message.failure_code == "session_required"
        assert not provider.sent


def test_proactive_alert_keeps_registered_phone(
    db: Session, access_world: AccessWorld, provider: FakeWhatsAppProvider
) -> None:
    world = access_world
    world.tenant.test_mode = True
    now = datetime.now(UTC)
    template = MessageTemplate(
        tenant_id=world.tenant.id,
        name="synthetic",
        meta_template_name="synthetic",
        category="utility",
        status="approved",
        body_preview="Aviso",
    )
    db.add_all(
        [
            template,
            AllowedNumber(tenant_id=world.tenant.id, phone_e164=world.contact.phone_e164),
            WhatsAppSession(
                tenant_id=world.tenant.id,
                contact_id=world.contact.id,
                phone_e164=SENDER,
                expires_at=now + timedelta(hours=1),
            ),
        ]
    )
    db.flush()
    message = OutboundMessage(
        tenant_id=world.tenant.id,
        contact_id=world.contact.id,
        kind="template",
        category="utility",
        body_rendered="Aviso",
        template_id=template.id,
        params=[],
        status="queued",
    )
    queue(db, message)
    assert message.status == "sent"
    assert provider.sent[0]["to"] == world.contact.phone_e164


@pytest.mark.parametrize("blocked_by", ["budget", "kill_switch"])
def test_authentication_keeps_budget_and_kill_switch(
    db: Session,
    access_world: AccessWorld,
    provider: FakeWhatsAppProvider,
    monkeypatch: pytest.MonkeyPatch,
    blocked_by: str,
) -> None:
    world = access_world
    world.tenant.test_mode = False
    sender_activity(db, world, datetime.now(UTC) - timedelta(seconds=1))
    if blocked_by == "budget":
        monkeypatch.setattr("lockus.messaging.worker.budget_allows", lambda *_: False)
    else:
        monkeypatch.setattr("lockus.messaging.worker.setting_enabled", lambda *_: True)
    message = auth_message(world)
    queue(db, message)
    if blocked_by == "budget":
        assert (message.status, message.failure_code) == (
            "blocked_by_budget",
            "blocked_by_budget",
        )
    else:
        assert message.status == "queued"
    assert not provider.sent
    assert db.scalar(select(UsageEvent.id).where(UsageEvent.source_id == message.id)) is None
