"""Tenant message history."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime

from lockus.api.deps import Database, TenantScope
from lockus.messaging import queries
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/messages", tags=["messages"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]


@router.get("")
def list_messages(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
    status: Literal[
        "queued", "sending", "sent", "delivered", "read", "failed", "expired", "blocked_by_budget"
    ]
    | None = None,
    customer_id: UUID | None = None,
    contact_id: UUID | None = None,
    since: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    until: Annotated[AwareDatetime | None, Query(alias="to")] = None,
) -> dict[str, object]:
    return queries.messages(
        db,
        context.tenant_id,
        cursor,
        limit,
        actor.user.role == "viewer",
        status,
        customer_id,
        contact_id,
        since,
        until,
    )
