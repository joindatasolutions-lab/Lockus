"""Asignaciones temporales: PostgreSQL arbitra los solapes concurrentes."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Customer, UnitCustomerAssignment
from lockus.db.models.wialon import Unit
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor
from lockus.domain.clients.common import find
from lockus.domain.clients.schemas import AssignmentClose, AssignmentCreate, AssignmentView
from lockus.security.rbac import TenantContext


def history(
    db: Session,
    context: TenantContext,
    unit_id: UUID,
    cursor: str | None,
    limit: int,
) -> tuple[list[AssignmentView], str | None]:
    find(db, context, Unit, unit_id)
    model = UnitCustomerAssignment
    query = (
        select(model, Customer.name)
        .join(
            Customer, (Customer.tenant_id == model.tenant_id) & (Customer.id == model.customer_id)
        )
        .where(model.tenant_id == context.tenant_id, model.unit_id == unit_id)
    )
    if cursor:
        query = query.where(tuple_(model.created_at, model.id) < decode_cursor(cursor))
    rows = db.execute(
        query.order_by(model.created_at.desc(), model.id.desc()).limit(limit + 1)
    ).all()
    views = [
        AssignmentView.model_validate(row).model_copy(update={"customer_name": name})
        for row, name in rows[:limit]
    ]
    next_cursor = encode_cursor(views[-1].created_at, views[-1].id) if len(rows) > limit else None
    return views, next_cursor


def create(
    db: Session,
    context: TenantContext,
    unit_id: UUID,
    actor_id: UUID | None,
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
    end_assignment(db, row, data.valid_to or datetime.now(UTC))
    return row


def end_assignment(db: Session, row: UnitCustomerAssignment, valid_to: datetime) -> None:
    """Cierra una asignación bajo el bloqueo de su unidad."""
    if valid_to <= row.valid_from:
        raise Problem(422, "validation_error")
    row.valid_to = valid_to
    db.flush()
