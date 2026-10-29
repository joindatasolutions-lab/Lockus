"""Process Meta events after their authenticated persistence."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from lockus.ai.gateway import answer_inbound
from lockus.db.models.customers import Contact
from lockus.db.models.events import OutboundMessage
from lockus.db.models.messaging import Conversation, InboundMessage
from lockus.db.models.queue import InboxEvent
from lockus.db.session import session_scope
from lockus.messaging.statuses import apply_status
from lockus.queue.claim import QueueEvent


def process_meta(row: QueueEvent) -> None:
    if not isinstance(row, InboxEvent):
        raise ValueError("invalid_inbox")
    item = row.payload.get("item")
    if not isinstance(item, dict):
        raise ValueError("invalid_payload")
    timestamp = item.get("timestamp")
    try:
        received_at = datetime.fromtimestamp(int(str(timestamp)), UTC)
    except ValueError, OverflowError, OSError:
        raise ValueError("invalid_timestamp") from None
    with session_scope() as session:
        if row.payload.get("kind") == "statuses":
            message = session.scalar(
                select(OutboundMessage)
                .where(
                    OutboundMessage.tenant_id == row.tenant_id,
                    OutboundMessage.wamid == item.get("id"),
                )
                .with_for_update()
            )
            if message and isinstance(item.get("status"), str):
                apply_status(message, item["status"], received_at)
            return
        sender = item.get("from")
        wamid = item.get("id")
        msg_type = item.get("type")
        if not all(isinstance(x, str) and x for x in (sender, wamid, msg_type)):
            raise ValueError("invalid_message")
        phone = "+" + str(sender).lstrip("+")
        contact = session.scalar(
            select(Contact)
            .where(Contact.tenant_id == row.tenant_id, Contact.phone_e164 == phone)
            .with_for_update()
        )
        if contact is None:
            return
        existing = session.scalar(
            select(InboundMessage.id).where(
                InboundMessage.tenant_id == row.tenant_id, InboundMessage.wamid == wamid
            )
        )
        if existing:
            return
        conversation = session.scalar(
            select(Conversation)
            .where(Conversation.tenant_id == row.tenant_id, Conversation.contact_id == contact.id)
            .with_for_update()
        )
        if conversation is None:
            conversation = Conversation(tenant_id=row.tenant_id, contact_id=contact.id)
            session.add(conversation)
            session.flush()
        if conversation.last_inbound_at is None or received_at > conversation.last_inbound_at:
            conversation.last_inbound_at = received_at
            conversation.window_expires_at = received_at + timedelta(hours=24)
        text = item.get("text")
        body = text.get("body") if isinstance(text, dict) else None
        inbound = InboundMessage(
            tenant_id=row.tenant_id,
            conversation_id=conversation.id,
            contact_id=contact.id,
            wamid=str(wamid),
            msg_type=str(msg_type),
            body=body if isinstance(body, str) else None,
            received_at=received_at,
            inbox_event_id=row.id,
        )
        session.add(inbound)
        session.flush()
        should_answer = (
            msg_type == "text"
            and isinstance(body, str)
            and conversation.status == "open"
            and conversation.window_expires_at is not None
            and conversation.window_expires_at > datetime.now(UTC)
        )
        if should_answer:
            answer_inbound(session, inbound)
