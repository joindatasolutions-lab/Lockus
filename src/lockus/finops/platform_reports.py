"""Platform-wide costs, available only through super-admin routes."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.db.models.finops import InfraCostEntry, UsageEvent


def costs(db: Session) -> dict[str, object]:
    usage = db.execute(
        select(UsageEvent.kind, func.sum(UsageEvent.cost_estimated_usd)).group_by(UsageEvent.kind)
    ).all()
    infra = db.execute(
        select(InfraCostEntry.service, func.sum(InfraCostEntry.amount_usd)).group_by(
            InfraCostEntry.service
        )
    ).all()
    return {
        "usage": [{"kind": kind, "cost_estimated_usd": amount} for kind, amount in usage],
        "infrastructure": [{"service": service, "cost_usd": amount} for service, amount in infra],
    }


def add_infra(db: Session, values: dict[str, object], actor: UUID) -> dict[str, object]:
    row = InfraCostEntry(**values, created_by=actor)
    db.add(row)
    db.flush()
    return {
        "id": row.id,
        "period_month": row.period_month,
        "service": row.service,
        "amount_usd": row.amount_usd,
        "source": row.source,
        "note": row.note,
    }
