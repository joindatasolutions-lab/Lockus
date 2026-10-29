"""Tenant-scoped usage reports; monetary fields are opt-in for super admins."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.events import GpsEvent, OutboundMessage
from lockus.db.models.finops import Budget, UsageEvent
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.finops.killswitch import kill_switch_active


def dashboard_summary(db: Session, tenant_id: UUID) -> dict[str, object]:
    now = datetime.now(UTC)
    today = datetime.combine(now.date(), time.min, UTC)
    messages = (
        db.scalar(
            select(func.count())
            .select_from(OutboundMessage)
            .where(OutboundMessage.tenant_id == tenant_id, OutboundMessage.created_at >= today)
        )
        or 0
    )
    failed = (
        db.scalar(
            select(func.count())
            .select_from(OutboundMessage)
            .where(
                OutboundMessage.tenant_id == tenant_id,
                OutboundMessage.status == "failed",
                OutboundMessage.created_at >= today,
            )
        )
        or 0
    )
    dead = sum(
        db.scalar(
            select(func.count())
            .select_from(table)
            .where(table.tenant_id == tenant_id, table.status == "dead")
        )
        or 0
        for table in (InboxEvent, OutboxEvent)
    )
    events = (
        db.scalar(
            select(func.count())
            .select_from(GpsEvent)
            .where(
                GpsEvent.tenant_id == tenant_id, GpsEvent.received_at >= now - timedelta(hours=24)
            )
        )
        or 0
    )
    consumed = (
        db.scalar(
            select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
                UsageEvent.tenant_id == tenant_id,
                UsageEvent.occurred_at >= today.replace(day=1),
                UsageEvent.kind == "whatsapp_message",
            )
        )
        or 0
    )
    budgets = []
    for budget in db.scalars(
        select(Budget).where(
            Budget.tenant_id == tenant_id,
            Budget.is_active.is_(True),
            Budget.metric.in_(("messages", "ai_calls")),
        )
    ):
        start = today if budget.period == "day" else today.replace(day=1)
        query = select(func.coalesce(func.sum(UsageEvent.quantity), 0)).where(
            UsageEvent.tenant_id == tenant_id,
            UsageEvent.occurred_at >= start,
            UsageEvent.occurred_at <= now,
            UsageEvent.kind
            == ("whatsapp_message" if budget.metric == "messages" else "openai_call"),
        )
        if budget.customer_id is not None:
            query = query.where(UsageEvent.customer_id == budget.customer_id)
        budgets.append(
            {
                "id": budget.id,
                "metric": budget.metric,
                "period": budget.period,
                "limit_value": budget.limit_value,
                "consumed": db.scalar(query) or 0,
            }
        )
    paused = kill_switch_active(db)
    return {
        "messages_today": messages,
        "failed_today": failed,
        "dead": dead,
        "messages_consumed_month": consumed,
        "budgets": budgets,
        "health": "paused" if paused else "attention" if dead or failed else "ok",
        "events_24h": events,
    }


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
