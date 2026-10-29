"""Administracion de permisos de contacto a unidad."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.domain.clients import access_grants
from lockus.domain.clients.schemas import GrantCreate, GrantView, Page
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/access-grants", tags=["access-grants"])
Manager = Annotated[Principal, Depends(require_role("admin", "super_admin"))]


@router.get("")
def list_grants(
    actor: Manager,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
    contact_id: UUID | None = None,
    unit_id: UUID | None = None,
) -> Page[GrantView]:
    rows, next_cursor = access_grants.list_grants(db, context, cursor, limit, contact_id, unit_id)
    return Page(items=[GrantView.model_validate(row) for row in rows], next_cursor=next_cursor)


@router.post("", status_code=201)
def grant_access(
    data: GrantCreate,
    actor: Manager,
    db: Database,
    context: TenantScope,
) -> GrantView:
    return GrantView.model_validate(access_grants.create(db, context, actor.user.id, data))


@router.post("/{grant_id}/revoke")
def revoke_access(grant_id: UUID, actor: Manager, db: Database, context: TenantScope) -> GrantView:
    return GrantView.model_validate(access_grants.revoke(db, context, grant_id))
