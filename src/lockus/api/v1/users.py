"""Gestion y revelacion auditada de contrasenas de usuarios."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response

from lockus.api.deps import Database, TenantScope
from lockus.domain.accounts import users
from lockus.domain.accounts.pagination import encode_cursor
from lockus.domain.accounts.password_access import password_target
from lockus.domain.accounts.response_schemas import CreatedUserView
from lockus.domain.accounts.schemas import PasswordReset, UserCreate, UserPatch, UserView
from lockus.security.audit import audit
from lockus.security.rbac import require_role, tenant_context
from lockus.security.sessions import Principal, revoke_sessions

router = APIRouter(prefix="/api/v1/users", tags=["users"])
Manager = Annotated[Principal, Depends(require_role("admin", "super_admin"))]


@router.get("")
def list_users(
    actor: Manager,
    db: Database,
    context: TenantScope,
    response: Response,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(100, ge=1, le=200),
) -> list[UserView]:
    rows = users.list_users(db, context, cursor, limit)
    if rows and len(rows) == limit:
        response.headers["X-Next-Cursor"] = encode_cursor(rows[-1].created_at, rows[-1].id)
    return [UserView.model_validate(user) for user in rows]


@router.post("", status_code=201, response_model=CreatedUserView, response_model_exclude_unset=True)
def create_user(
    data: UserCreate, actor: Manager, db: Database, context: TenantScope, response: Response
) -> object:
    user, password = users.create_user(db, actor.user, context.tenant_id, data)
    response.headers["Cache-Control"] = "no-store"
    return {"user": UserView.model_validate(user), "temporary_password": password}


@router.get("/{user_id}")
def get_user(user_id: UUID, actor: Manager, db: Database, context: TenantScope) -> UserView:
    return UserView.model_validate(users.find_user(db, context, user_id))


@router.patch("/{user_id}")
def patch_user(
    user_id: UUID, data: UserPatch, actor: Manager, db: Database, context: TenantScope
) -> UserView:
    return UserView.model_validate(
        users.patch_user(db, actor.user, users.find_user(db, context, user_id), data)
    )


@router.post("/{user_id}/revoke-sessions", status_code=204)
def revoke(user_id: UUID, actor: Manager, db: Database, context: TenantScope) -> None:
    user = users.find_user(db, context, user_id)
    revoke_sessions(db, user)
    audit(db, actor.user, "user.sessions_revoked", entity_id=str(user.id))


@router.post("/{user_id}/reset-password")
def reset(
    user_id: UUID,
    data: PasswordReset,
    actor: Manager,
    db: Database,
    context: TenantScope,
    response: Response,
) -> dict[str, str]:
    password = users.reset_password(
        db, actor.user, users.find_user(db, context, user_id), data.password
    )
    response.headers["Cache-Control"] = "no-store"
    return {"temporary_password": password}


@router.get("/{user_id}/password")
def reveal(
    user_id: UUID, actor: Manager, db: Database, request: Request, response: Response
) -> dict[str, str]:
    target = password_target(db, actor.user, user_id)
    if target.tenant_id:
        context = tenant_context(request, db, actor)
        target = users.find_user(db, context, user_id)
    response.headers["Cache-Control"] = "no-store"
    return {"password": users.reveal_password(db, actor.user, target)}
