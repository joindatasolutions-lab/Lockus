"""Tenant conversation history."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.messaging import queries
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "super_admin"))]


@router.get("")
def list_conversations(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, object]:
    return queries.conversations(db, context.tenant_id, cursor, limit)


@router.get("/{identifier}/messages")
def messages(
    identifier: UUID,
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, object]:
    return queries.conversation_messages(db, context.tenant_id, identifier, cursor, limit)
