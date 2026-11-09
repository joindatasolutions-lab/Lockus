"""Fixed commands inside an authenticated conversation, without an AI run."""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.models.customers import ConsentRecord, Contact, CustomerContact
from lockus.db.models.events import OutboundMessage
from lockus.db.models.messaging import Conversation
from lockus.db.models.queue import OutboxEvent
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.messaging.access import TEXTS


def reset_topic(
    db: Session, conversation: Conversation, access: WhatsAppSession, now: datetime
) -> None:
    """Reset memory and queue a normal, consented reply to the session number."""
    conversation.memory_since = now
    consent = db.scalar(
        select(ConsentRecord.decision)
        .where(
            ConsentRecord.tenant_id == access.tenant_id,
            ConsentRecord.contact_id == access.contact_id,
            ConsentRecord.occurred_at <= now,
        )
        .order_by(ConsentRecord.occurred_at.desc(), ConsentRecord.id.desc())
        .limit(1)
    )
    contact = db.scalar(
        select(Contact).where(
            Contact.tenant_id == access.tenant_id, Contact.id == access.contact_id
        )
    )
    if (
        consent != "opt_in"
        or contact is None
        or contact.status != "active"
        or access.revoked_at is not None
        or access.expires_at <= now
        or conversation.status != "open"
        or conversation.window_expires_at is None
        or conversation.window_expires_at <= now
    ):
        return
    customers = db.scalars(
        select(CustomerContact.customer_id).where(
            CustomerContact.tenant_id == access.tenant_id,
            CustomerContact.contact_id == access.contact_id,
        )
    ).all()
    message_id = uuid.uuid7()
    db.add(
        OutboundMessage(
            id=message_id,
            # Igual al limite `memory_since`: el filtro del historial es estricto, asi que esta
            # confirmacion fija no entra a la memoria del tema nuevo.
            created_at=now,
            tenant_id=access.tenant_id,
            customer_id=customers[0] if len(customers) == 1 else None,
            contact_id=access.contact_id,
            conversation_id=conversation.id,
            destination_phone_e164=access.phone_e164,
            authentication=False,
            kind="text",
            category="service",
            body_rendered=TEXTS["new_topic"],
            params=[],
            status="queued",
        )
    )
    db.add(
        OutboxEvent(
            tenant_id=access.tenant_id,
            dedupe_key=f"new-topic:{message_id}",
            payload={"outbound_message_id": str(message_id)},
            kind="send_message",
        )
    )
