"""Rutas de plataforma y tenant actual."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from lockus.api.deps import Authenticated, Database, TenantScope
from lockus.domain.accounts import tenants
from lockus.domain.accounts.pagination import encode_cursor
from lockus.domain.accounts.schemas import TenantCreate, TenantPatch, TestMode, UserCreate, UserView
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/tenants", tags=["tenants"])
SuperAdmin = Annotated[Principal, Depends(require_role("super_admin"))]


@router.get("/current")
def current(actor: Authenticated, db: Database, context: TenantScope) -> dict[str, object]:
    return tenants.tenant_view(tenants.get_tenant(db, context.tenant_id))


@router.patch("/current/test-mode")
def test_mode(
    data: TestMode, actor: Authenticated, db: Database, context: TenantScope
) -> dict[str, object]:
    return tenants.tenant_view(
        tenants.set_test_mode(db, actor.user, context.tenant_id, data.test_mode)
    )


@router.get("")
def list_tenants(
    actor: SuperAdmin,
    db: Database,
    response: Response,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(100, ge=1, le=200),
) -> list[dict[str, object]]:
    rows = tenants.list_tenants(db, cursor, limit)
    if rows and len(rows) == limit:
        response.headers["X-Next-Cursor"] = encode_cursor(rows[-1].created_at, rows[-1].id)
    return [tenants.tenant_view(t) for t in rows]


@router.post("", status_code=201)
def create(data: TenantCreate, actor: SuperAdmin, db: Database) -> dict[str, object]:
    return tenants.tenant_view(tenants.create_tenant(db, actor.user, data))


@router.patch("/{tenant_id}")
def patch(tenant_id: UUID, data: TenantPatch, actor: SuperAdmin, db: Database) -> dict[str, object]:
    return tenants.tenant_view(tenants.patch_tenant(db, actor.user, tenant_id, data))


@router.post("/{tenant_id}/admins", status_code=201)
def admin(
    tenant_id: UUID, data: UserCreate, actor: SuperAdmin, db: Database, response: Response
) -> dict[str, object]:
    user, password = tenants.first_admin(db, actor.user, tenant_id, data)
    response.headers["Cache-Control"] = "no-store"
    return {"user": UserView.model_validate(user), "temporary_password": password}
