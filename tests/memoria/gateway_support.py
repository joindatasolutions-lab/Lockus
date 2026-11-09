"""Synthetic authenticated WhatsApp scenarios shared by memory gateway tests."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from uuid import uuid7

import pytest
from sqlalchemy import select

from lockus.db.models.customers import ConsentRecord, Contact, Customer, CustomerContact
from lockus.db.models.messaging import Conversation
from lockus.db.models.queue import InboxEvent
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.messaging.inbound import process_meta
from lockus.security.meta_payload import seal_meta_item

if TYPE_CHECKING:
    from tests.memoria.conftest import MemoryWorld


@dataclass
class GatewayWorld:
    memory: MemoryWorld
    access: WhatsAppSession

    def send(self, text: str, conversation: Conversation | None = None) -> InboxEvent:
        db = self.memory.db
        target = conversation or self.memory.conversation
        access = db.scalar(
            select(WhatsAppSession)
            .where(
                WhatsAppSession.tenant_id == target.tenant_id,
                WhatsAppSession.contact_id == target.contact_id,
            )
            .order_by(WhatsAppSession.started_at.desc())
            .limit(1)
        )
        assert access is not None
        row = InboxEvent(
            tenant_id=target.tenant_id,
            source="meta",
            dedupe_key=f"memory:{uuid7()}",
            payload={
                "kind": "messages",
                **seal_meta_item(
                    {
                        "timestamp": str(int(datetime.now(UTC).timestamp())),
                        "from": access.phone_e164,
                        "id": f"memory:{uuid7()}",
                        "type": "text",
                        "text": {"body": text},
                    }
                ),
            },
        )
        db.add(row)
        db.commit()
        process_meta(row)
        db.expire_all()
        return row


@pytest.fixture
def gateway_world(memory_world: MemoryWorld) -> GatewayWorld:
    world = memory_world
    world.since = datetime.now(UTC) - timedelta(minutes=10)
    sessions = []
    for conversation in (
        world.conversation,
        world.other_conversation,
        world.foreign_conversation,
    ):
        contact = world.db.get(Contact, conversation.contact_id)
        assert contact is not None
        customer = Customer(
            tenant_id=contact.tenant_id, name=f"Synthetic memory customer {contact.full_name}"
        )
        world.db.add(customer)
        world.db.flush()
        conversation.window_expires_at = datetime.now(UTC) + timedelta(hours=24)
        access = WhatsAppSession(
            tenant_id=contact.tenant_id,
            contact_id=contact.id,
            phone_e164=contact.phone_e164,
            started_at=world.since,
            expires_at=datetime.now(UTC) + timedelta(hours=24),
        )
        sessions.append(access)
        world.db.add_all(
            [
                access,
                CustomerContact(
                    tenant_id=contact.tenant_id,
                    customer_id=customer.id,
                    contact_id=contact.id,
                ),
                ConsentRecord(
                    tenant_id=contact.tenant_id,
                    contact_id=contact.id,
                    decision="opt_in",
                    source="admin_import",
                    occurred_at=world.since - timedelta(days=1),
                ),
            ]
        )
    world.db.commit()
    return GatewayWorld(world, sessions[0])
