"""Deny-by-default authorization for a contact and a unit."""

from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lockus.db.models.customers import (
    ConsentRecord,
    Contact,
    CustomerContact,
    UnitAccessGrant,
    UnitCustomerAssignment,
)
from lockus.db.models.wialon import Unit


def authorize_unit_access(
    session: Session, contact: Contact, unit: Unit, *, now: datetime | None = None
) -> bool:
    now = now or datetime.now(UTC)
    if contact.status != "active" or contact.tenant_id != unit.tenant_id:
        return False
    consent = session.scalar(
        select(ConsentRecord.decision)
        .where(
            ConsentRecord.tenant_id == contact.tenant_id,
            ConsentRecord.contact_id == contact.id,
            ConsentRecord.occurred_at <= now,
        )
        .order_by(ConsentRecord.occurred_at.desc(), ConsentRecord.id.desc())
        .limit(1)
    )
    if consent != "opt_in":
        return False
    grant = session.scalar(
        select(UnitAccessGrant.id)
        .where(
            UnitAccessGrant.tenant_id == contact.tenant_id,
            UnitAccessGrant.contact_id == contact.id,
            UnitAccessGrant.unit_id == unit.id,
            UnitAccessGrant.revoked_at.is_(None),
            UnitAccessGrant.valid_from <= now,
            or_(UnitAccessGrant.valid_until.is_(None), UnitAccessGrant.valid_until > now),
        )
        .limit(1)
    )
    if grant is None:
        return False
    linked = session.scalar(
        select(UnitCustomerAssignment.id)
        .join(
            CustomerContact,
            (CustomerContact.tenant_id == UnitCustomerAssignment.tenant_id)
            & (CustomerContact.customer_id == UnitCustomerAssignment.customer_id),
        )
        .where(
            UnitCustomerAssignment.tenant_id == contact.tenant_id,
            UnitCustomerAssignment.unit_id == unit.id,
            UnitCustomerAssignment.valid_from <= now,
            or_(UnitCustomerAssignment.valid_to.is_(None), UnitCustomerAssignment.valid_to > now),
            CustomerContact.contact_id == contact.id,
        )
        .limit(1)
    )
    return linked is not None
