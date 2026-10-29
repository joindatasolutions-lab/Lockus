"""Purga acotada de datos con retencion vencida, sin modificar auditoria."""

import re
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from sqlalchemy import delete, text, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from lockus.core.config import Settings
from lockus.db.models.capture import WialonRawPayload
from lockus.db.models.finops import UsageEvent
from lockus.db.models.messaging import InboundMessage
from lockus.db.models.queue import InboxEvent
from lockus.db.partitions import _month


def purge(db: Session, settings: Settings, now: datetime | None = None) -> dict[str, int]:
    now = now or datetime.now(UTC)
    db.execute(text("SET LOCAL lockus.allow_purge = 'on'"))
    raw_cutoff = now - timedelta(days=settings.RETENTION_RAW_DAYS)
    raw = db.execute(delete(WialonRawPayload).where(WialonRawPayload.received_at < raw_cutoff))
    inbox = db.execute(
        update(InboxEvent).where(InboxEvent.received_at < raw_cutoff).values(payload={})
    )
    message_cutoff = _month(now.date(), -settings.RETENTION_MESSAGES_MONTHS)
    usage_cutoff = _month(now.date(), -settings.RETENTION_USAGE_MONTHS)
    messages = db.execute(delete(InboundMessage).where(InboundMessage.created_at < message_cutoff))
    usage = db.execute(delete(UsageEvent).where(UsageEvent.created_at < usage_cutoff))
    partitions = 0
    for parent, months in (
        ("eventos_gps", settings.RETENTION_GPS_MONTHS),
        ("mensajes_salientes", settings.RETENTION_MESSAGES_MONTHS),
    ):
        cutoff = _month(now.date(), -months)
        rows = db.execute(
            text(
                "SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid=i.inhrelid "
                "WHERE i.inhparent=to_regclass(:parent)"
            ),
            {"parent": parent},
        ).scalars()
        for name in rows:
            match = re.fullmatch(re.escape(parent) + r"_(\d{4})_(\d{2})", name)
            if not match:
                continue
            year, month = map(int, match.groups())
            if not 1 <= month <= 12 or _month(datetime(year, month, 1).date(), 1) > cutoff:
                continue
            quote = db.get_bind().dialect.identifier_preparer.quote
            db.execute(text(f"ALTER TABLE {quote(parent)} DETACH PARTITION {quote(name)}"))
            db.execute(text(f"DROP TABLE {quote(name)}"))
            partitions += 1
    return {
        "raw": cast(CursorResult[Any], raw).rowcount,
        "inbox": cast(CursorResult[Any], inbox).rowcount,
        "messages": cast(CursorResult[Any], messages).rowcount,
        "usage": cast(CursorResult[Any], usage).rowcount,
        "partitions": partitions,
    }
