"""Consultas con contexto obligatorio, cursor descendente y cambios validados."""

from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import Select, select, tuple_
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import (
    ConsentRecord,
    Contact,
    Customer,
    UnitAccessGrant,
    UnitCustomerAssignment,
)
from lockus.db.models.wialon import Unit
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor
from lockus.security.rbac import TenantContext

type Entity = Customer | Contact | Unit | ConsentRecord | UnitCustomerAssignment | UnitAccessGrant


def find[T: Entity](
    db: Session,
    context: TenantContext,
    model: type[T],
    identifier: UUID,
    *,
    for_update: bool = False,
) -> T:
    query = select(model).where(model.tenant_id == context.tenant_id, model.id == identifier)
    if for_update:
        # La identidad puede haber sido leida antes de esperar el bloqueo.
        query = query.with_for_update().execution_options(populate_existing=True)
    row = db.scalar(query)
    if row is None:
        raise Problem(404, "not_found")
    return row


def paginate[T: Entity](
    db: Session,
    context: TenantContext,
    model: type[T],
    query: Select[T],
    cursor: str | None,
    limit: int,
) -> tuple[list[T], str | None]:
    query = query.where(model.tenant_id == context.tenant_id)
    if cursor:
        query = query.where(tuple_(model.created_at, model.id) < decode_cursor(cursor))
    rows = list(
        db.scalars(query.order_by(model.created_at.desc(), model.id.desc()).limit(limit + 1))
    )
    more = len(rows) > limit
    rows = rows[:limit]
    next_cursor = encode_cursor(rows[-1].created_at, rows[-1].id) if more else None
    return rows, next_cursor


def patch[T: Customer | Contact | Unit](db: Session, row: T, data: BaseModel) -> T:
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is None and key in {"name", "full_name", "phone_e164", "status"}:
            raise Problem(422, "validation_error")
        setattr(row, key, value)
    row.updated_at = datetime.now(UTC)
    db.flush()
    return row
