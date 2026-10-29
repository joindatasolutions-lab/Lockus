"""Template management."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.messaging import crud
from lockus.messaging.schemas import TemplateCreate, TemplatePatch, TemplateStatus
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/templates", tags=["templates"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]
Writer = Annotated[Principal, Depends(require_role("admin", "operator", "super_admin"))]
Admin = Annotated[Principal, Depends(require_role("admin", "super_admin"))]


@router.get("")
def list_templates(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, object]:
    return crud.list_templates(db, context.tenant_id, cursor, limit)


@router.post("", status_code=201)
def create(
    data: TemplateCreate, actor: Writer, db: Database, context: TenantScope
) -> dict[str, object]:
    return crud.template_view(crud.create_template(db, context.tenant_id, data))


@router.patch("/{identifier}")
def patch(
    identifier: UUID, data: TemplatePatch, actor: Writer, db: Database, context: TenantScope
) -> dict[str, object]:
    return crud.template_view(
        crud.patch_template(db, crud.template(db, context.tenant_id, identifier), data)
    )


@router.post("/{identifier}/status")
def status(
    identifier: UUID, data: TemplateStatus, actor: Admin, db: Database, context: TenantScope
) -> dict[str, object]:
    row = crud.template(db, context.tenant_id, identifier)
    return crud.template_view(crud.set_template_status(db, row, data.status))
