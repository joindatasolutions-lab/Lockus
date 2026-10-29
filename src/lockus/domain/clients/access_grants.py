"""Accesos solo para contactos del cliente propietario actual de la unidad."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import (
    Contact,
    CustomerContact,
    UnitAccessGrant,
    UnitCustomerAssignment,
)
from lockus.db.models.wialon import Unit
from lockus.domain.clients.common import find, paginate
from lockus.domain.clients.schemas import GrantCreate
from lockus.security.rbac import TenantContext


def list_grants(
    db: Session,
    context: TenantContext,
    cursor: str | None,
    limit: int,
    contact_id: UUID | None,
    unit_id: UUID | None,
) -> tuple[list[UnitAccessGrant], str | None]:
    query = select(UnitAccessGrant)
    if contact_id:
        find(db, context, Contact, contact_id)
        query = query.where(UnitAccessGrant.contact_id == contact_id)
    if unit_id:
        find(db, context, Unit, unit_id)
        query = query.where(UnitAccessGrant.unit_id == unit_id)
    return paginate(db, context, UnitAccessGrant, query, cursor, limit)


def create(
    db: Session,
    context: TenantContext,
    actor_id: UUID,
    data: GrantCreate,
) -> UnitAccessGrant:
    find(db, context, Contact, data.contact_id, for_update=True)
    find(db, context, Unit, data.unit_id, for_update=True)
    now = datetime.now(UTC)
    if data.valid_until is not None and data.valid_until <= now:
        raise Problem(422, "validation_error")
    owned = db.scalar(
        select(UnitCustomerAssignment.id)
        .join(
            CustomerContact,
            (CustomerContact.tenant_id == UnitCustomerAssignment.tenant_id)
            & (CustomerContact.customer_id == UnitCustomerAssignment.customer_id),
        )
        .where(
            UnitCustomerAssignment.tenant_id == context.tenant_id,
            CustomerContact.tenant_id == context.tenant_id,
            CustomerContact.contact_id == data.contact_id,
            UnitCustomerAssignment.unit_id == data.unit_id,
            UnitCustomerAssignment.valid_from <= now,
            or_(UnitCustomerAssignment.valid_to.is_(None), UnitCustomerAssignment.valid_to > now),
        )
        .limit(1)
    )
    if owned is None:
        raise Problem(422, "unit_not_owned_by_customer")
    row = UnitAccessGrant(
        tenant_id=context.tenant_id, granted_by=actor_id, valid_from=now, **data.model_dump()
    )
    db.add(row)
    db.flush()
    return row


def revoke(db: Session, context: TenantContext, grant_id: UUID) -> UnitAccessGrant:
    row = find(db, context, UnitAccessGrant, grant_id, for_update=True)
    if row.revoked_at is None:
        row.revoked_at = datetime.now(UTC)
        db.flush()
    return row
