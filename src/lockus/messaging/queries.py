"""Queries for test numbers and message history."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from lockus.core.logging import mask_phone
from lockus.core.problems import Problem
from lockus.db.models.capture import TestNumber
from lockus.db.models.customers import Contact
from lockus.db.models.events import OutboundMessage
from lockus.db.models.messaging import Conversation, InboundMessage
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor
from lockus.messaging.pagination import paginate
from lockus.messaging.schemas import TestNumberCreate, TestNumberPatch


def numbers(db: Session, tenant: UUID, cursor: str | None, limit: int) -> dict[str, object]:
    rows, next_cursor = paginate(db, TestNumber, tenant, cursor, limit)
    return {"items": [number_view(row) for row in rows], "next_cursor": next_cursor}


def number_view(row: TestNumber) -> dict[str, object]:
    return {
        key: getattr(row, key) for key in ("id", "phone_e164", "label", "is_active", "created_at")
    }


def create_number(
    db: Session, tenant: UUID, actor: UUID, data: TestNumberCreate
) -> dict[str, object]:
    row = TestNumber(tenant_id=tenant, created_by=actor, **data.model_dump())
    db.add(row)
    db.flush()
    return number_view(row)


def patch_number(
    db: Session, tenant: UUID, identifier: UUID, data: TestNumberPatch
) -> dict[str, object]:
    row = db.scalar(
        select(TestNumber).where(TestNumber.tenant_id == tenant, TestNumber.id == identifier)
    )
    if row is None:
        raise Problem(404, "not_found")
    for key, value in data.model_dump(exclude_unset=True).items():
        if key == "is_active" and value is None:
            raise Problem(422, "validation_error")
        setattr(row, key, value)
    db.flush()
    return number_view(row)


def delete_number(db: Session, tenant: UUID, identifier: UUID) -> None:
    row = db.scalar(
        select(TestNumber).where(TestNumber.tenant_id == tenant, TestNumber.id == identifier)
    )
    if row is None:
        raise Problem(404, "not_found")
    db.delete(row)
    db.flush()


def messages(
    db: Session,
    tenant: UUID,
    cursor: str | None,
    limit: int,
    viewer: bool,
    status: str | None = None,
    customer_id: UUID | None = None,
    contact_id: UUID | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> dict[str, object]:
    query = (
        select(
            OutboundMessage,
            func.coalesce(OutboundMessage.destination_phone_e164, Contact.phone_e164),
        )
        .join(
            Contact,
            (Contact.tenant_id == OutboundMessage.tenant_id)
            & (Contact.id == OutboundMessage.contact_id),
        )
        .where(OutboundMessage.tenant_id == tenant)
    )
    if since and until and since > until:
        raise Problem(422, "validation_error")
    if status is not None:
        query = query.where(OutboundMessage.status == status)
    if customer_id is not None:
        query = query.where(OutboundMessage.customer_id == customer_id)
    if contact_id is not None:
        query = query.where(OutboundMessage.contact_id == contact_id)
    if since is not None:
        query = query.where(OutboundMessage.created_at >= since)
    if until is not None:
        query = query.where(OutboundMessage.created_at <= until)
    if cursor is not None:
        query = query.where(
            tuple_(OutboundMessage.created_at, OutboundMessage.id) < decode_cursor(cursor)
        )
    rows = list(
        db.execute(
            query.order_by(OutboundMessage.created_at.desc(), OutboundMessage.id.desc()).limit(
                limit + 1
            )
        )
    )
    more = len(rows) > limit
    rows = rows[:limit]
    result: list[dict[str, object]] = []
    for row, phone in rows:
        item = {
            key: getattr(row, key)
            for key in (
                "id",
                "customer_id",
                "contact_id",
                "kind",
                "category",
                "status",
                "failure_code",
                "wamid",
                "created_at",
                "sent_at",
                "delivered_at",
                "read_at",
            )
        }
        item["phone_e164"] = mask_phone(phone) if viewer else phone
        if not viewer:
            item["body_rendered"] = row.body_rendered
        result.append(item)
    next_cursor = encode_cursor(rows[-1][0].created_at, rows[-1][0].id) if more else None
    return {"items": result, "next_cursor": next_cursor}


def conversations(db: Session, tenant: UUID, cursor: str | None, limit: int) -> dict[str, object]:
    rows, next_cursor = paginate(db, Conversation, tenant, cursor, limit)
    items = [
        {
            key: getattr(row, key)
            for key in (
                "id",
                "contact_id",
                "status",
                "last_inbound_at",
                "window_expires_at",
                "needs_human",
                "created_at",
            )
        }
        for row in rows
    ]
    return {"items": items, "next_cursor": next_cursor}


def conversation_messages(
    db: Session, tenant: UUID, identifier: UUID, cursor: str | None, limit: int
) -> dict[str, object]:
    row = db.scalar(
        select(Conversation).where(Conversation.tenant_id == tenant, Conversation.id == identifier)
    )
    if row is None:
        raise Problem(404, "not_found")
    incoming_query = select(InboundMessage).where(
        InboundMessage.tenant_id == tenant, InboundMessage.conversation_id == identifier
    )
    outgoing_query = select(OutboundMessage).where(
        OutboundMessage.tenant_id == tenant, OutboundMessage.conversation_id == identifier
    )
    if cursor is not None:
        boundary = decode_cursor(cursor)
        incoming_query = incoming_query.where(
            tuple_(InboundMessage.created_at, InboundMessage.id) < boundary
        )
        outgoing_query = outgoing_query.where(
            tuple_(OutboundMessage.created_at, OutboundMessage.id) < boundary
        )
    incoming = db.scalars(
        incoming_query.order_by(InboundMessage.created_at.desc(), InboundMessage.id.desc()).limit(
            limit + 1
        )
    )
    result: list[tuple[datetime, UUID, dict[str, object]]] = [
        (
            message.created_at,
            message.id,
            {
                "id": message.id,
                "wamid": message.wamid,
                "kind": message.msg_type,
                "body": message.body,
                "at": message.received_at,
                "direction": "inbound",
            },
        )
        for message in incoming
    ]
    outgoing = db.scalars(
        outgoing_query.order_by(OutboundMessage.created_at.desc(), OutboundMessage.id.desc()).limit(
            limit + 1
        )
    )
    result.extend(
        (
            message.created_at,
            message.id,
            {
                "id": message.id,
                "wamid": message.wamid,
                "kind": message.kind,
                "body": message.body_rendered,
                "at": message.created_at,
                "direction": "outbound",
            },
        )
        for message in outgoing
    )
    result.sort(key=lambda item: (item[0], item[1]), reverse=True)
    more = len(result) > limit
    result = result[:limit]
    next_cursor = encode_cursor(result[-1][0], result[-1][1]) if more else None
    return {"items": [item for _, _, item in result], "next_cursor": next_cursor}
