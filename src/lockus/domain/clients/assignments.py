"""Asignaciones temporales: PostgreSQL arbitra los solapes concurrentes."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Customer, UnitCustomerAssignment
from lockus.db.models.wialon import Unit
from lockus.domain.clients.common import find, paginate
from lockus.domain.clients.schemas import AssignmentClose, AssignmentCreate
from lockus.security.rbac import TenantContext


def history(
    db: Session,
    context: TenantContext,
    unit_id: UUID,
    cursor: str | None,
    limit: int,
) -> tuple[list[UnitCustomerAssignment], str | None]:
    find(db, context, Unit, unit_id)
    return paginate(
        db,
        context,
        UnitCustomerAssignment,
        select(UnitCustomerAssignment).where(UnitCustomerAssignment.unit_id == unit_id),
        cursor,
        limit,
    )


def create(
    db: Session,
    context: TenantContext,
    unit_id: UUID,
    actor_id: UUID,
    data: AssignmentCreate,
) -> UnitCustomerAssignment:
    find(db, context, Unit, unit_id, for_update=True)
    find(db, context, Customer, data.customer_id)
    row = UnitCustomerAssignment(
        tenant_id=context.tenant_id, unit_id=unit_id, created_by=actor_id, **data.model_dump()
    )
    db.add(row)
    db.flush()
    return row


def close(
    db: Session,
    context: TenantContext,
    assignment_id: UUID,
    data: AssignmentClose,
) -> UnitCustomerAssignment:
    row = find(db, context, UnitCustomerAssignment, assignment_id)
    find(db, context, Unit, row.unit_id, for_update=True)
    row = find(db, context, UnitCustomerAssignment, assignment_id, for_update=True)
    if row.valid_to is not None:
        raise Problem(409, "conflict")
    valid_to = data.valid_to or datetime.now(UTC)
    if valid_to <= row.valid_from:
        raise Problem(422, "validation_error")
    row.valid_to = valid_to
    db.flush()
    return row
