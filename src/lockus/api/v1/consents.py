"""API de insercion e historico inmutable de consentimiento."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.domain.clients import consents
from lockus.domain.clients.schemas import ConsentCreate, ConsentView, Page
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/contacts", tags=["consents"])
Manager = Annotated[Principal, Depends(require_role("admin", "operator", "super_admin"))]


@router.get("/{contact_id}/consents")
def list_consents(
    contact_id: UUID,
    actor: Manager,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> Page[ConsentView]:
    rows, next_cursor = consents.history(db, context, contact_id, cursor, limit)
    return Page(items=[ConsentView.model_validate(row) for row in rows], next_cursor=next_cursor)


@router.post("/{contact_id}/consents", status_code=201)
def record_consent(
    contact_id: UUID,
    data: ConsentCreate,
    actor: Manager,
    db: Database,
    context: TenantScope,
) -> ConsentView:
    return ConsentView.model_validate(consents.record(db, context, contact_id, actor.user.id, data))
