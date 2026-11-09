"""Process Meta events after their authenticated persistence."""

import re
from contextlib import suppress
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from lockus.ai.gateway import answer_inbound
from lockus.core.config import get_settings
from lockus.db.models.events import OutboundMessage
from lockus.db.models.messaging import Conversation, InboundMessage
from lockus.db.models.queue import InboxEvent
from lockus.db.session import session_scope
from lockus.messaging.access import route_access
from lockus.messaging.conversation_commands import reset_topic
from lockus.messaging.statuses import apply_status
from lockus.queue.claim import QueueEvent
from lockus.queue.pubsub import get_publisher
from lockus.security.meta_payload import open_meta_item, redact_meta_payload, seal_meta_item


def _protect_legacy(row: InboxEvent) -> None:
    """Seal pre-upgrade queue bodies before parsing can fail and enter retry/DLQ."""
    if not isinstance(row.payload.get("item"), dict):
        return
    with session_scope() as session:
        saved = session.scalar(
            select(InboxEvent)
            .where(InboxEvent.tenant_id == row.tenant_id, InboxEvent.id == row.id)
            .with_for_update()
        )
        payload = saved.payload if saved is not None else row.payload
        item = payload.get("item")
        if isinstance(item, dict):
            payload = {"kind": payload.get("kind"), **seal_meta_item(item)}
            if saved is not None:
                saved.payload = payload
        row.payload = payload


def process_meta(row: QueueEvent) -> None:
    if not isinstance(row, InboxEvent):
        raise ValueError("invalid_inbox")
    _protect_legacy(row)
    if row.payload.get("item") == "***":
        return
    item = open_meta_item(row.payload)
    timestamp = item.get("timestamp")
    try:
        received_at = datetime.fromtimestamp(int(str(timestamp)), UTC)
    except ValueError, OverflowError, OSError:
        raise ValueError("invalid_timestamp") from None
    with session_scope() as session:
        saved = session.scalar(
            select(InboxEvent)
            .where(InboxEvent.tenant_id == row.tenant_id, InboxEvent.id == row.id)
            .with_for_update()
        )
        if saved is not None and saved.payload.get("item") == "***":
            return
        if row.payload.get("kind") == "statuses":
            message = session.scalar(
                select(OutboundMessage)
                .where(
                    OutboundMessage.tenant_id == row.tenant_id,
                    OutboundMessage.wamid == item.get("id"),
                )
                .with_for_update()
            )
            status = item.get("status")
            if message and isinstance(status, str):
                apply_status(message, status, received_at)
            return
        sender = item.get("from")
        wamid = item.get("id")
        msg_type = item.get("type")
        if not all(isinstance(x, str) and x for x in (sender, wamid, msg_type)):
            raise ValueError("invalid_message")
        phone = "+" + str(sender).lstrip("+")
        if re.fullmatch(r"\+[1-9][0-9]{7,14}", phone) is None:
            raise ValueError("invalid_sender")
        text = item.get("text")
        body = text.get("body") if isinstance(text, dict) else None
        auth = route_access(
            session,
            row.tenant_id,
            phone,
            str(wamid),
            body if isinstance(body, str) else None,
            received_at,
        )
        # Redaction commits with authentication and counters, before the gateway commits.
        session.execute(
            update(InboxEvent)
            .where(InboxEvent.tenant_id == row.tenant_id, InboxEvent.id == row.id)
            .values(payload=redact_meta_payload(row.payload))
        )
        if auth is None:
            session.commit()
            with suppress(Exception):
                get_publisher().publish(
                    get_settings().PUBSUB_TOPIC_OUTBOUND, str(row.id).encode(), {}
                )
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
            .where(
                Conversation.tenant_id == row.tenant_id, Conversation.contact_id == auth.contact_id
            )
            .with_for_update()
        )
        if conversation is None:
            conversation = Conversation(tenant_id=row.tenant_id, contact_id=auth.contact_id)
            session.add(conversation)
            session.flush()
        if conversation.last_inbound_at is None or received_at > conversation.last_inbound_at:
            conversation.last_inbound_at = received_at
            conversation.window_expires_at = received_at + timedelta(hours=24)
        if msg_type == "text" and isinstance(body, str) and body.strip().upper() == "NUEVA":
            reset_topic(session, conversation, auth, datetime.now(UTC))
            session.commit()
            with suppress(Exception):
                get_publisher().publish(
                    get_settings().PUBSUB_TOPIC_OUTBOUND, str(row.id).encode(), {}
                )
            return
        inbound = InboundMessage(
            tenant_id=row.tenant_id,
            conversation_id=conversation.id,
            contact_id=auth.contact_id,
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
