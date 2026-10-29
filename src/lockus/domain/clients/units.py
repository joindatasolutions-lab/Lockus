"""Inventario de unidades sin escrituras a Wialon."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lockus.db.models.customers import Customer, UnitCustomerAssignment
from lockus.db.models.wialon import Unit
from lockus.domain.clients.common import find, paginate, patch
from lockus.domain.clients.schemas import UnitPatch
from lockus.security.rbac import TenantContext


def get(db: Session, context: TenantContext, unit_id: UUID) -> Unit:
    return find(db, context, Unit, unit_id)


def update(db: Session, context: TenantContext, unit_id: UUID, data: UnitPatch) -> Unit:
    return patch(db, get(db, context, unit_id), data)


def list_units(
    db: Session,
    context: TenantContext,
    cursor: str | None,
    limit: int,
    q: str | None,
    customer_id: UUID | None,
) -> tuple[list[Unit], str | None]:
    query = select(Unit)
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
        now = datetime.now(UTC)
        query = query.where(
            select(UnitCustomerAssignment.id)
            .where(
                UnitCustomerAssignment.tenant_id == context.tenant_id,
                UnitCustomerAssignment.unit_id == Unit.id,
                UnitCustomerAssignment.customer_id == customer_id,
                UnitCustomerAssignment.valid_from <= now,
                or_(
                    UnitCustomerAssignment.valid_to.is_(None), UnitCustomerAssignment.valid_to > now
                ),
            )
            .exists()
        )
    return paginate(db, context, Unit, query, cursor, limit)
