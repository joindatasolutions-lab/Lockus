"""Evaluate active budgets against the current immutable consumption ledger."""

import uuid
from datetime import UTC, datetime, time
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from lockus.db.models.core import AuditLog
from lockus.db.models.finops import Budget, UsageEvent


def budget_allows(
    session: Session, tenant_id: uuid.UUID, customer_id: uuid.UUID | None, now: datetime
) -> bool:
    budgets = session.scalars(
        select(Budget)
        .where(
            Budget.is_active.is_(True),
            or_(
                Budget.scope_type == "platform",
                (Budget.scope_type == "tenant") & (Budget.tenant_id == tenant_id),
                (Budget.scope_type == "customer")
                & (Budget.tenant_id == tenant_id)
                & (Budget.customer_id == customer_id),
            ),
        )
        .order_by(Budget.id)
        .with_for_update()
    ).all()
    blocked = False
    for budget in budgets:
        start_date = now.date() if budget.period == "day" else now.date().replace(day=1)
        start = datetime.combine(start_date, time.min, tzinfo=UTC)
        query = select(
            func.coalesce(
                func.sum(
                    UsageEvent.quantity
                    if budget.metric in ("messages", "ai_calls")
                    else UsageEvent.cost_estimated_usd
                ),
                0,
            )
        ).where(UsageEvent.occurred_at >= start, UsageEvent.occurred_at <= now)
        if budget.scope_type != "platform":
            query = query.where(UsageEvent.tenant_id == tenant_id)
        if budget.scope_type == "customer":
            query = query.where(UsageEvent.customer_id == customer_id)
        if budget.metric == "messages":
            query = query.where(UsageEvent.kind == "whatsapp_message")
        elif budget.metric in ("ai_calls", "ai_cost_usd"):
            query = query.where(UsageEvent.kind == "openai_call")
        consumed = Decimal(session.scalar(query) or 0)
        if consumed < budget.limit_value:
            continue
        if budget.notified_period != start_date or budget.action == "block":
            session.add(
                AuditLog(
                    tenant_id=tenant_id,
                    action="budget.blocked" if budget.action == "block" else "budget.alert",
                    entity_type="budget",
                    entity_id=str(budget.id),
                    detail={"period": start_date.isoformat()},
                )
            )
            budget.notified_period = start_date
        blocked = blocked or budget.action == "block"
    return not blocked
