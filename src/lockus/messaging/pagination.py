"""Descending tenant-scoped cursor pagination for messaging entities."""

from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from lockus.db.models.capture import TestNumber
from lockus.db.models.events import MessageTemplate, NotificationRule
from lockus.db.models.messaging import Conversation
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor

type Entity = TestNumber | MessageTemplate | NotificationRule | Conversation


def paginate[T: Entity](
    db: Session, model: type[T], tenant: UUID, cursor: str | None, limit: int
) -> tuple[list[T], str | None]:
    query = select(model).where(model.tenant_id == tenant)
    if cursor is not None:
        query = query.where(tuple_(model.created_at, model.id) < decode_cursor(cursor))
    rows = list(
        db.scalars(query.order_by(model.created_at.desc(), model.id.desc()).limit(limit + 1))
    )
    more = len(rows) > limit
    rows = rows[:limit]
    return rows, encode_cursor(rows[-1].created_at, rows[-1].id) if more else None
