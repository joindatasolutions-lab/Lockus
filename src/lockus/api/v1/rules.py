"""Tenant notification rules."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.domain.clients import contacts
from lockus.domain.clients.schemas import ContactView
from lockus.domain.response_types import Page
from lockus.messaging import crud
from lockus.messaging import recipients as recipient_queries
from lockus.messaging.response_schemas import RuleView
from lockus.messaging.schemas import Recipients, RuleCreate, RulePatch
from lockus.security.audit import audit
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/rules", tags=["rules"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]
Writer = Annotated[Principal, Depends(require_role("admin", "operator", "super_admin"))]


@router.get("", response_model=Page[RuleView], response_model_exclude_unset=True)
def list_rules(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> object:
    return crud.list_rules(db, context.tenant_id, cursor, limit)


@router.post("", status_code=201, response_model=RuleView, response_model_exclude_unset=True)
def create(data: RuleCreate, actor: Writer, db: Database, context: TenantScope) -> object:
    row = crud.create_rule(db, context.tenant_id, actor.user.id, data)
    audit(db, actor.user, "rule.created", tenant_id=context.tenant_id, entity_id=str(row.id))
    return crud.rule_view(row)


@router.get("/{identifier}", response_model=RuleView, response_model_exclude_unset=True)
def get(identifier: UUID, actor: Reader, db: Database, context: TenantScope) -> object:
    return crud.rule_view(crud.rule(db, context.tenant_id, identifier))


@router.patch("/{identifier}", response_model=RuleView, response_model_exclude_unset=True)
def patch(
    identifier: UUID, data: RulePatch, actor: Writer, db: Database, context: TenantScope
) -> object:
    return crud.rule_view(
        crud.patch_rule(db, context.tenant_id, crud.rule(db, context.tenant_id, identifier), data)
    )


@router.get("/{identifier}/recipients")
def list_recipients(
    identifier: UUID,
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> Page[ContactView]:
    rows, next_cursor = recipient_queries.list_recipients(db, context, identifier, cursor, limit)
    return Page(
        items=[contacts.view(db, context, row, actor.user.role) for row in rows],
        next_cursor=next_cursor,
    )


@router.put("/{identifier}/recipients", status_code=204)
def recipients(
    identifier: UUID, data: Recipients, actor: Writer, db: Database, context: TenantScope
) -> None:
    crud.replace_recipients(
        db, context.tenant_id, crud.rule(db, context.tenant_id, identifier), data.contact_ids
    )
