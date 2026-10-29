"""Consulta paginada de auditoria, sin modificar el registro inmutable."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

from lockus.api.deps import Database
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor
from lockus.ops.health import audit_page
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/audit-log", tags=["audit"])
Reader = Annotated[Principal, Depends(require_role("admin", "super_admin"))]


class AuditItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    tenant_id: UUID | None
    actor_user_id: UUID | None
    actor_role: str | None
    action: str
    entity_type: str | None
    entity_id: str | None
    created_at: datetime


class AuditPage(BaseModel):
    items: list[AuditItem]
    next_cursor: str | None


@router.get("", response_model=AuditPage)
def list_audit(
    actor: Reader,
    db: Database,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> object:
    rows = audit_page(db, actor.user.tenant_id, decode_cursor(cursor) if cursor else None, limit)
    page = rows[:limit]
    return {
        "items": page,
        "next_cursor": encode_cursor(page[-1].created_at, page[-1].id)
        if len(rows) > limit
        else None,
    }
