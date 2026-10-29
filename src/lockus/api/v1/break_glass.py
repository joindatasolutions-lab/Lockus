"""Administracion de acceso temporal visible al tenant afectado."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from lockus.api.deps import Database
from lockus.domain.accounts import break_glass
from lockus.domain.accounts.pagination import encode_cursor
from lockus.domain.accounts.response_schemas import BreakGlassView
from lockus.domain.accounts.schemas import GrantCreate
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/break-glass", tags=["break-glass"])
Manager = Annotated[Principal, Depends(require_role("admin", "super_admin"))]
SuperAdmin = Annotated[Principal, Depends(require_role("super_admin"))]


@router.get("", response_model=list[BreakGlassView], response_model_exclude_unset=True)
def grants(
    actor: Manager,
    db: Database,
    response: Response,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(100, ge=1, le=200),
) -> object:
    rows = break_glass.list_grants(db, actor.user, cursor, limit)
    if rows and len(rows) == limit:
        response.headers["X-Next-Cursor"] = encode_cursor(rows[-1].created_at, rows[-1].id)
    return [break_glass.grant_view(g) for g in rows]


@router.post("", status_code=201, response_model=BreakGlassView, response_model_exclude_unset=True)
def create(data: GrantCreate, actor: SuperAdmin, db: Database) -> object:
    return break_glass.grant_view(break_glass.create_grant(db, actor.user, data))


@router.delete("/{grant_id}", status_code=204)
def revoke(grant_id: UUID, actor: Manager, db: Database) -> None:
    break_glass.revoke_grant(db, actor.user, grant_id)
