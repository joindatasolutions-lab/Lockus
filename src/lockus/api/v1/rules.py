"""Tenant notification rules."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.messaging import crud
from lockus.messaging.schemas import Recipients, RuleCreate, RulePatch
from lockus.security.audit import audit
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/rules", tags=["rules"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]
Writer = Annotated[Principal, Depends(require_role("admin", "operator", "super_admin"))]


@router.get("")
def list_rules(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, object]:
    return crud.list_rules(db, context.tenant_id, cursor, limit)


@router.post("", status_code=201)
def create(
    data: RuleCreate, actor: Writer, db: Database, context: TenantScope
) -> dict[str, object]:
    row = crud.create_rule(db, context.tenant_id, actor.user.id, data)
    audit(db, actor.user, "rule.created", tenant_id=context.tenant_id, entity_id=str(row.id))
    return crud.rule_view(row)


@router.get("/{identifier}")
def get(identifier: UUID, actor: Reader, db: Database, context: TenantScope) -> dict[str, object]:
    return crud.rule_view(crud.rule(db, context.tenant_id, identifier))


@router.patch("/{identifier}")
def patch(
    identifier: UUID, data: RulePatch, actor: Writer, db: Database, context: TenantScope
) -> dict[str, object]:
    return crud.rule_view(
        crud.patch_rule(db, context.tenant_id, crud.rule(db, context.tenant_id, identifier), data)
    )


@router.put("/{identifier}/recipients", status_code=204)
def recipients(
    identifier: UUID, data: Recipients, actor: Writer, db: Database, context: TenantScope
) -> None:
    crud.replace_recipients(
        db, context.tenant_id, crud.rule(db, context.tenant_id, identifier), data.contact_ids
    )
