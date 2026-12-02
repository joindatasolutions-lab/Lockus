"""Rutas de clientes y sus contactos; autorizacion y adaptacion HTTP."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.domain.clients import bulk_assignments, contacts, customers
from lockus.domain.clients.bulk_assignments import BulkAssignmentCreate, BulkAssignmentResult
from lockus.domain.clients.schemas import (
    ContactLink,
    ContactView,
    CustomerCreate,
    CustomerPatch,
    CustomerView,
    LinkView,
    Page,
    Status,
)
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/customers", tags=["customers"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]
Writer = Annotated[Principal, Depends(require_role("admin", "operator", "super_admin"))]


@router.get("")
def list_customers(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
    q: str | None = Query(None, max_length=500),
    status: Status | None = None,
    search: str | None = Query(None, max_length=500),
) -> Page[CustomerView]:
    rows, next_cursor = customers.list_customers(db, context, cursor, limit, search or q, status)
    return Page(items=[CustomerView.model_validate(row) for row in rows], next_cursor=next_cursor)


@router.post("", status_code=201)
def create_customer(
    data: CustomerCreate,
    actor: Writer,
    db: Database,
    context: TenantScope,
) -> CustomerView:
    return CustomerView.model_validate(customers.create(db, context, data))


@router.get("/{customer_id}")
def get_customer(
    customer_id: UUID, actor: Reader, db: Database, context: TenantScope
) -> CustomerView:
    return CustomerView.model_validate(customers.get(db, context, customer_id))


@router.post("/{customer_id}/unit-assignments")
def assign_units(
    customer_id: UUID,
    data: BulkAssignmentCreate,
    actor: Writer,
    db: Database,
    context: TenantScope,
) -> BulkAssignmentResult:
    return bulk_assignments.create(db, context, customer_id, actor.user.id, data)


@router.patch("/{customer_id}")
def patch_customer(
    customer_id: UUID,
    data: CustomerPatch,
    actor: Writer,
    db: Database,
    context: TenantScope,
) -> CustomerView:
    return CustomerView.model_validate(customers.update(db, context, customer_id, data))


@router.get("/{customer_id}/contacts")
def list_customer_contacts(
    customer_id: UUID,
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> Page[ContactView]:
    rows, next_cursor = customers.list_linked_contacts(db, context, customer_id, cursor, limit)
    return Page(
        items=[contacts.view(db, context, row, actor.user.role) for row in rows],
        next_cursor=next_cursor,
    )


@router.post("/{customer_id}/contacts", status_code=201)
def link_contact(
    customer_id: UUID,
    data: ContactLink,
    actor: Writer,
    db: Database,
    context: TenantScope,
) -> LinkView:
    return LinkView.model_validate(customers.link(db, context, customer_id, data))


@router.delete("/{customer_id}/contacts/{contact_id}", status_code=204)
def unlink_contact(
    customer_id: UUID,
    contact_id: UUID,
    actor: Writer,
    db: Database,
    context: TenantScope,
) -> None:
    customers.unlink(db, context, customer_id, contact_id)
