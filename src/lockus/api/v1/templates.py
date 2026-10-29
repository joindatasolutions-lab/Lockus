"""Template management."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.domain.response_types import Page
from lockus.messaging import crud
from lockus.messaging.response_schemas import TemplateView
from lockus.messaging.schemas import TemplateCreate, TemplatePatch, TemplateStatus
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/templates", tags=["templates"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]
Writer = Annotated[Principal, Depends(require_role("admin", "operator", "super_admin"))]
Admin = Annotated[Principal, Depends(require_role("admin", "super_admin"))]


@router.get("", response_model=Page[TemplateView], response_model_exclude_unset=True)
def list_templates(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> object:
    return crud.list_templates(db, context.tenant_id, cursor, limit)


@router.post("", status_code=201, response_model=TemplateView, response_model_exclude_unset=True)
def create(data: TemplateCreate, actor: Writer, db: Database, context: TenantScope) -> object:
    return crud.template_view(crud.create_template(db, context.tenant_id, data))


@router.patch("/{identifier}", response_model=TemplateView, response_model_exclude_unset=True)
def patch(
    identifier: UUID, data: TemplatePatch, actor: Writer, db: Database, context: TenantScope
) -> object:
    return crud.template_view(
        crud.patch_template(db, crud.template(db, context.tenant_id, identifier), data)
    )


@router.post("/{identifier}/status", response_model=TemplateView, response_model_exclude_unset=True)
def status(
    identifier: UUID, data: TemplateStatus, actor: Admin, db: Database, context: TenantScope
) -> object:
    row = crud.template(db, context.tenant_id, identifier)
    return crud.template_view(crud.set_template_status(db, row, data.status))
