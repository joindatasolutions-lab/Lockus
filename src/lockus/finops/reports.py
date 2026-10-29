"""Tenant-scoped usage reports; monetary fields are opt-in for super admins."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.finops import UsageEvent


def bounds(start: date, end: date) -> tuple[datetime, datetime]:
    if start > end or (end - start).days > 365:
        raise Problem(422, "validation_error")
    return datetime.combine(start, time.min, UTC), datetime.combine(
        end + timedelta(days=1), time.min, UTC
    )


def customer_usage(
    db: Session, tenant_id: UUID, customer_id: UUID, start: date, end: date, costs: bool
) -> list[dict[str, object]]:
    low, high = bounds(start, end)
    day = func.date(func.timezone("UTC", UsageEvent.occurred_at))
    category = func.coalesce(UsageEvent.category, "")
    direction = func.coalesce(UsageEvent.direction, "")
    rows = db.execute(
        select(
            day,
            UsageEvent.kind,
            category,
            direction,
            func.sum(UsageEvent.quantity),
            func.sum(UsageEvent.cost_estimated_usd),
            func.sum(case((UsageEvent.cost_status == "pending_official_rate", 1), else_=0)),
            func.sum(case((UsageEvent.cost_status == "estimated", 1), else_=0)),
        )
        .where(
            UsageEvent.tenant_id == tenant_id,
            UsageEvent.customer_id == customer_id,
            UsageEvent.occurred_at >= low,
            UsageEvent.occurred_at < high,
        )
        .group_by(day, UsageEvent.kind, category, direction)
        .order_by(day, UsageEvent.kind, category, direction)
    ).all()
    result = []
    for day_value, kind, cat, direct, quantity, amount, pending, estimated in rows:
        item: dict[str, object] = {
            "date": day_value,
            "kind": kind,
            "category": cat,
            "direction": direct,
            "quantity": quantity,
        }
        if costs:
            item["cost_estimated_usd"] = None if pending else amount
            item["cost_status"] = (
                "pending_official_rate" if pending else "estimated" if estimated else "not_billable"
            )
        result.append(item)
    return result
