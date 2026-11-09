"""Real PostgreSQL scenarios for session-scoped conversation memory."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid7

import pytest
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.customers import Contact
from lockus.db.models.events import OutboundMessage
from lockus.db.models.messaging import Conversation, InboundMessage
from lockus.db.partitions import ensure_partitions
from tests.ai.conftest import world as world
from tests.memoria.gateway_support import gateway_world as gateway_world
from tests.support.factories import make_tenant


@dataclass
class MemoryWorld:
    db: Session
    conversation: Conversation
    other_conversation: Conversation
    foreign_conversation: Conversation
    since: datetime

    def inbound(self, body: str | None, seconds: int = 1, **overrides: object) -> InboundMessage:
        message = InboundMessage(
            **{
                "tenant_id": self.conversation.tenant_id,
                "conversation_id": self.conversation.id,
                "contact_id": self.conversation.contact_id,
                "wamid": f"synthetic-{uuid7()}",
                "msg_type": "text",
                "body": body,
                "received_at": self.since + timedelta(seconds=seconds),
                **overrides,
            }
        )
        self.db.add(message)
        self.db.flush()
        return message

    def outbound(self, body: str, seconds: int = 1, **overrides: object) -> OutboundMessage:
        message = OutboundMessage(
            **{
                "tenant_id": self.conversation.tenant_id,
                "conversation_id": self.conversation.id,
                "contact_id": self.conversation.contact_id,
                "kind": "text",
                "category": "service",
                "body_rendered": body,
                "created_at": self.since + timedelta(seconds=seconds),
                "status": "sent",
                "provider": "fake",
                **overrides,
            }
        )
        self.db.add(message)
        self.db.flush()
        return message


@pytest.fixture
def memory_world(clean_db: str) -> Iterator[MemoryWorld]:
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
        foreign_tenant = make_tenant(db)
        contacts = [
            Contact(tenant_id=tenant.id, full_name="Synthetic A", phone_e164="+525555550001"),
            Contact(tenant_id=tenant.id, full_name="Synthetic B", phone_e164="+525555550002"),
            Contact(
                tenant_id=foreign_tenant.id,
                full_name="Synthetic foreign",
                phone_e164="+525555550001",
            ),
        ]
        db.add_all(contacts)
        db.flush()
        conversations = [
            Conversation(tenant_id=contact.tenant_id, contact_id=contact.id) for contact in contacts
        ]
        db.add_all(conversations)
        ensure_partitions(db, months_ahead=1, tables=("mensajes_salientes",))
        db.flush()
        yield MemoryWorld(db, *conversations, since=datetime.now(UTC))
