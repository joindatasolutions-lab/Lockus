"""Contactos y consentimiento vigente, con enmascarado para lectores."""

from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lockus.core.logging import mask_phone
from lockus.db.models.customers import ConsentRecord, Contact
from lockus.domain.clients.common import find, paginate, patch
from lockus.domain.clients.schemas import ContactCreate, ContactPatch, ContactView
from lockus.security.rbac import TenantContext


def get(db: Session, context: TenantContext, contact_id: UUID) -> Contact:
    return find(db, context, Contact, contact_id)


def update(db: Session, context: TenantContext, contact_id: UUID, data: ContactPatch) -> Contact:
    return patch(db, get(db, context, contact_id), data)


def list_contacts(
    db: Session,
    context: TenantContext,
    cursor: str | None,
    limit: int,
    q: str | None,
) -> tuple[list[Contact], str | None]:
    query = select(Contact)
    if q:
        query = query.where(
            or_(
                Contact.full_name.icontains(q, autoescape=True),
                Contact.phone_e164.icontains(q, autoescape=True),
            )
        )
    return paginate(db, context, Contact, query, cursor, limit)


def create(db: Session, context: TenantContext, data: ContactCreate) -> Contact:
    row = Contact(tenant_id=context.tenant_id, **data.model_dump())
    db.add(row)
    db.flush()
    return row


def current_consent(db: Session, context: TenantContext, contact_id: UUID) -> ConsentRecord | None:
    find(db, context, Contact, contact_id)
    return db.scalar(
        select(ConsentRecord)
        .where(
            ConsentRecord.tenant_id == context.tenant_id,
            ConsentRecord.contact_id == contact_id,
        )
        .order_by(ConsentRecord.occurred_at.desc(), ConsentRecord.id.desc())
        .limit(1)
    )


def view(db: Session, context: TenantContext, row: Contact, role: str) -> ContactView:
    result = ContactView.model_validate(row)
    consent = current_consent(db, context, row.id)
    if consent:
        # Validar el literal del registro sin convertir el contrato en un str libre.
        result = ContactView.model_validate(
            {**result.model_dump(), "current_consent": consent.decision}
        )
    if role == "viewer":
        result.phone_e164 = mask_phone(row.phone_e164)
    return result
