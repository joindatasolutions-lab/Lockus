"""Budget administration for a granted tenant."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Customer
from lockus.db.models.finops import Budget
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor


def list_budgets(
    db: Session, tenant: UUID, include_costs: bool, cursor: str | None, limit: int
) -> tuple[list[Budget], str | None]:
    query = select(Budget).where(Budget.tenant_id == tenant)
    if not include_costs:
        query = query.where(Budget.metric.in_(["messages", "ai_calls"]))
    if cursor:
        query = query.where(tuple_(Budget.created_at, Budget.id) < decode_cursor(cursor))
    rows = list(
        db.scalars(query.order_by(Budget.created_at.desc(), Budget.id.desc()).limit(limit + 1))
    )
    more = len(rows) > limit
    rows = rows[:limit]
    return rows, encode_cursor(rows[-1].created_at, rows[-1].id) if more else None


def get_budget(db: Session, tenant: UUID, identifier: UUID, include_costs: bool) -> Budget:
    row = db.scalar(select(Budget).where(Budget.tenant_id == tenant, Budget.id == identifier))
    if row is None or (not include_costs and row.metric not in ("messages", "ai_calls")):
        raise Problem(404, "not_found")
    return row


def create_budget(db: Session, tenant: UUID, data: dict[str, object], actor: UUID) -> Budget:
    customer_id = data.get("customer_id")
    if isinstance(customer_id, UUID) and (
        db.scalar(
            select(Customer.id).where(Customer.tenant_id == tenant, Customer.id == customer_id)
        )
        is None
    ):
        raise Problem(404, "not_found")
    scope = "customer" if customer_id is not None else "tenant"
    row = Budget(tenant_id=tenant, scope_type=scope, created_by=actor, **data)
    db.add(row)
    db.flush()
    return row


def edit_budget(db: Session, row: Budget, data: dict[str, object]) -> Budget:
    for name, value in data.items():
        setattr(row, name, value)
    row.updated_at = datetime.now(UTC)
    db.flush()
    return row


def delete_budget(db: Session, row: Budget) -> None:
    db.delete(row)
    db.flush()


def list_platform(db: Session, cursor: str | None, limit: int) -> tuple[list[Budget], str | None]:
    query = select(Budget).where(Budget.scope_type == "platform")
    if cursor:
        query = query.where(tuple_(Budget.created_at, Budget.id) < decode_cursor(cursor))
    rows = list(
        db.scalars(query.order_by(Budget.created_at.desc(), Budget.id.desc()).limit(limit + 1))
    )
    more = len(rows) > limit
    rows = rows[:limit]
    return rows, encode_cursor(rows[-1].created_at, rows[-1].id) if more else None


def get_platform(db: Session, identifier: UUID) -> Budget:
    row = db.scalar(select(Budget).where(Budget.id == identifier, Budget.scope_type == "platform"))
    if row is None:
        raise Problem(404, "not_found")
    return row


def create_platform(db: Session, values: dict[str, object], actor: UUID) -> Budget:
    row = Budget(
        scope_type="platform", tenant_id=None, customer_id=None, created_by=actor, **values
    )
    db.add(row)
    db.flush()
    return row
