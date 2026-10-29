"""Lecturas operativas y auditoria bajo el alcance autorizado."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from lockus.db.models.core import AuditLog
from lockus.db.models.events import GpsEvent
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.db.models.wialon import WialonIntegration
from lockus.db.partitions import missing_next_month
from lockus.finops.killswitch import kill_switch_active


def platform_health(db: Session) -> dict[str, object]:
    queues: dict[str, dict[str, int]] = {}
    for name, table in (("inbox", InboxEvent), ("outbox", OutboxEvent)):
        rows = db.execute(select(table.status, func.count()).group_by(table.status)).all()
        counts = {status: count for status, count in rows}
        queues[name] = {"pending": counts.get("pending", 0), "dead": counts.get("dead", 0)}
    integrations = db.execute(
        select(WialonIntegration.id, WialonIntegration.name, func.max(GpsEvent.received_at))
        .outerjoin(
            GpsEvent,
            (GpsEvent.integration_id == WialonIntegration.id)
            & (GpsEvent.tenant_id == WialonIntegration.tenant_id),
        )
        .group_by(WialonIntegration.id, WialonIntegration.name)
    ).all()
    return {
        "queues": queues,
        "integrations": [
            {"id": row.id, "name": row.name, "last_event_at": row[2]} for row in integrations
        ],
        "next_partition_present": not missing_next_month(db.connection()),
        "kill_switch": kill_switch_active(db),
    }


def audit_page(
    db: Session, tenant_id: UUID | None, cursor: tuple[datetime, UUID] | None, limit: int
) -> list[AuditLog]:
    query = select(AuditLog)
    if tenant_id is not None:
        query = query.where(AuditLog.tenant_id == tenant_id)
    if cursor:
        created, identifier = cursor
        query = query.where(tuple_(AuditLog.created_at, AuditLog.id) < (created, identifier))
    rows = list(
        db.scalars(query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit + 1))
    )
    return rows
