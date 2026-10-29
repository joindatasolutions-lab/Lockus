"""Clientes y vinculos de contactos bajo aislamiento por organizacion."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Contact, Customer, CustomerContact
from lockus.domain.clients.common import find, paginate, patch
from lockus.domain.clients.schemas import ContactLink, CustomerCreate, CustomerPatch
from lockus.security.rbac import TenantContext


def get(db: Session, context: TenantContext, customer_id: UUID) -> Customer:
    return find(db, context, Customer, customer_id)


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
