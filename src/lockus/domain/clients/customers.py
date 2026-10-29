"""Clientes y vinculos de contactos bajo aislamiento por organizacion."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Contact, Customer, CustomerContact, UnitCustomerAssignment
from lockus.domain.clients.common import find, paginate, patch
from lockus.domain.clients.schemas import ContactLink, CustomerCreate, CustomerPatch
from lockus.security.rbac import TenantContext


def get(db: Session, context: TenantContext, customer_id: UUID) -> Customer:
    return find(db, context, Customer, customer_id)


def summary_counts(db: Session, context: TenantContext, customer_id: UUID) -> dict[str, int]:
    get(db, context, customer_id)
    now = datetime.now(UTC)
    contacts = (
        db.scalar(
            select(func.count())
            .select_from(CustomerContact)
            .where(
                CustomerContact.tenant_id == context.tenant_id,
                CustomerContact.customer_id == customer_id,
            )
        )
        or 0
    )
    units = (
        db.scalar(
            select(func.count())
            .select_from(UnitCustomerAssignment)
            .where(
                UnitCustomerAssignment.tenant_id == context.tenant_id,
                UnitCustomerAssignment.customer_id == customer_id,
                UnitCustomerAssignment.valid_from <= now,
                or_(
                    UnitCustomerAssignment.valid_to.is_(None), UnitCustomerAssignment.valid_to > now
                ),
            )
        )
        or 0
    )
    return {"contacts": contacts, "units": units}


def update(db: Session, context: TenantContext, customer_id: UUID, data: CustomerPatch) -> Customer:
    return patch(db, get(db, context, customer_id), data)


def list_customers(
    db: Session,
    context: TenantContext,
    cursor: str | None,
    limit: int,
    q: str | None,
    status: str | None,
) -> tuple[list[Customer], str | None]:
    query = select(Customer)
    if q:
        query = query.where(Customer.name.icontains(q, autoescape=True))
    if status:
        query = query.where(Customer.status == status)
    return paginate(db, context, Customer, query, cursor, limit)


def create(db: Session, context: TenantContext, data: CustomerCreate) -> Customer:
    row = Customer(tenant_id=context.tenant_id, **data.model_dump())
    db.add(row)
    db.flush()
    return row


def link(
    db: Session, context: TenantContext, customer_id: UUID, data: ContactLink
) -> CustomerContact:
    find(db, context, Customer, customer_id)
    find(db, context, Contact, data.contact_id)
    row = CustomerContact(tenant_id=context.tenant_id, customer_id=customer_id, **data.model_dump())
    db.add(row)
    db.flush()
    return row


def unlink(db: Session, context: TenantContext, customer_id: UUID, contact_id: UUID) -> None:
    find(db, context, Customer, customer_id)
    find(db, context, Contact, contact_id, for_update=True)
    row = db.scalar(
        select(CustomerContact).where(
            CustomerContact.tenant_id == context.tenant_id,
            CustomerContact.customer_id == customer_id,
            CustomerContact.contact_id == contact_id,
        )
    )
    if row is None:
        raise Problem(404, "not_found")
    db.delete(row)
    db.flush()


def list_linked_contacts(
    db: Session, context: TenantContext, customer_id: UUID, cursor: str | None, limit: int
) -> tuple[list[Contact], str | None]:
    get(db, context, customer_id)
    query = (
        select(Contact)
        .join(
            CustomerContact,
            (CustomerContact.tenant_id == Contact.tenant_id)
            & (CustomerContact.contact_id == Contact.id),
        )
        .where(CustomerContact.customer_id == customer_id)
    )
    return paginate(db, context, Contact, query, cursor, limit)
