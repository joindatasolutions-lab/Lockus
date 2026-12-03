"""Deny-by-default authorization for a contact and a unit."""

from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lockus.db.models.customers import (
    Contact,
    CustomerContact,
    UnitAccessGrant,
    UnitCustomerAssignment,
)
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.db.models.wialon import Unit
from lockus.domain.clients.consents import chat_decision
from lockus.domain.wialon_users import allowed_units
from lockus.security.rbac import TenantContext


def authorize_unit_access(
    session: Session,
    contact: Contact,
    unit: Unit,
    *,
    now: datetime | None = None,
    access: WhatsAppSession | None = None,
) -> bool:
    now = now or datetime.now(UTC)
    if contact.status != "active" or contact.tenant_id != unit.tenant_id:
        return False
    consent = chat_decision(
        session,
        contact.tenant_id,
        contact.id,
        access.phone_e164 if access is not None else contact.phone_e164,
        now,
    )
    if consent != "opt_in":
        return False
    if access is not None:
        if (
            access.tenant_id != contact.tenant_id
            or access.contact_id != contact.id
            or access.revoked_at is not None
            or not access.started_at <= now < access.expires_at
        ):
            return False
        if access.method == "wialon":
            return (
                access.customer_id is not None
                and access.wialon_user_id is not None
                and access.phone_e164 == contact.phone_e164
                and unit.id
                in allowed_units(
                    session,
                    TenantContext(contact.tenant_id),
                    access.customer_id,
                    frozenset({unit.external_id})
                    if unit.external_id in (access.visible_wialon_units or [])
                    else frozenset(),
                    now,
                )
            )
        if access.method != "lockus":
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
