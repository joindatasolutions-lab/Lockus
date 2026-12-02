"""Inventario de unidades sin escrituras a Wialon."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Select, or_, select, tuple_
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Customer, UnitCustomerAssignment
from lockus.db.models.wialon import Unit
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor
from lockus.domain.clients.common import find, patch
from lockus.domain.clients.schemas import CurrentCustomer, UnitPatch, UnitView
from lockus.security.rbac import TenantContext


def get(db: Session, context: TenantContext, unit_id: UUID) -> Unit:
    return find(db, context, Unit, unit_id)


def update(db: Session, context: TenantContext, unit_id: UUID, data: UnitPatch) -> Unit:
    return patch(db, get(db, context, unit_id), data)


def inventory_query(context: TenantContext) -> Select[Unit, Customer]:
    now = datetime.now(UTC)
    return (
        select(Unit, Customer)
        .outerjoin(
            UnitCustomerAssignment,
            (UnitCustomerAssignment.tenant_id == Unit.tenant_id)
            & (UnitCustomerAssignment.unit_id == Unit.id)
            & (UnitCustomerAssignment.valid_from <= now)
            & or_(UnitCustomerAssignment.valid_to.is_(None), UnitCustomerAssignment.valid_to > now),
        )
        .outerjoin(
            Customer,
            (Customer.tenant_id == UnitCustomerAssignment.tenant_id)
            & (Customer.id == UnitCustomerAssignment.customer_id),
        )
        .where(Unit.tenant_id == context.tenant_id)
    )


def inventory_view(unit: Unit, customer: Customer | None) -> UnitView:
    return UnitView.model_validate(unit).model_copy(
        update={"current_customer": CurrentCustomer.model_validate(customer) if customer else None}
    )


def view(db: Session, context: TenantContext, unit_id: UUID) -> UnitView:
    row = db.execute(inventory_query(context).where(Unit.id == unit_id)).first()
    if row is None:
        raise Problem(404, "not_found")
    return inventory_view(*row)


def list_units(
    db: Session,
    context: TenantContext,
    cursor: str | None,
    limit: int,
    q: str | None,
    customer_id: UUID | None,
    *,
    search: str | None = None,
    unassigned: bool = False,
) -> tuple[list[UnitView], str | None]:
    query = inventory_query(context)
    if search:
        query = query.where(Unit.name.icontains(search, autoescape=True))
    if q:
        query = query.where(
            or_(
                Unit.name.icontains(q, autoescape=True),
                Unit.alias.icontains(q, autoescape=True),
                Unit.plate.icontains(q, autoescape=True),
            )
        )
    if customer_id:
        find(db, context, Customer, customer_id)
        query = query.where(Customer.id == customer_id)
    if unassigned:
        query = query.where(UnitCustomerAssignment.id.is_(None))
    if cursor:
        query = query.where(tuple_(Unit.created_at, Unit.id) < decode_cursor(cursor))
    rows = db.execute(query.order_by(Unit.created_at.desc(), Unit.id.desc()).limit(limit + 1)).all()
    views = [inventory_view(*row) for row in rows[:limit]]
    next_cursor = encode_cursor(views[-1].created_at, views[-1].id) if len(rows) > limit else None
    return views, next_cursor
