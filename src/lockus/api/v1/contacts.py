"""Contactos: telefono visible segun el rol de la sesion."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.domain.clients import contacts
from lockus.domain.clients.schemas import ContactCreate, ContactPatch, ContactView, Page
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/contacts", tags=["contacts"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]
Writer = Annotated[Principal, Depends(require_role("admin", "operator", "super_admin"))]


@router.get("")
def list_contacts(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
    q: str | None = Query(None, max_length=500),
) -> Page[ContactView]:
    rows, next_cursor = contacts.list_contacts(db, context, cursor, limit, q)
    return Page(
        items=[contacts.view(db, context, row, actor.user.role) for row in rows],
        next_cursor=next_cursor,
    )


@router.post("", status_code=201)
def create_contact(
    data: ContactCreate,
    actor: Writer,
    db: Database,
    context: TenantScope,
) -> ContactView:
    return contacts.view(db, context, contacts.create(db, context, data), actor.user.role)


@router.get("/{contact_id}")
def get_contact(contact_id: UUID, actor: Reader, db: Database, context: TenantScope) -> ContactView:
    return contacts.view(db, context, contacts.get(db, context, contact_id), actor.user.role)


@router.patch("/{contact_id}")
def patch_contact(
    contact_id: UUID,
    data: ContactPatch,
    actor: Writer,
    db: Database,
    context: TenantScope,
) -> ContactView:
    row = contacts.update(db, context, contact_id, data)
    return contacts.view(db, context, row, actor.user.role)
