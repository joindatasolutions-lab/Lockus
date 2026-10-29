"""Test number allowlist."""

from uuid import UUID

from fastapi import APIRouter, Query

from lockus.api.deps import Authenticated, Database, TenantScope
from lockus.messaging import queries
from lockus.messaging.schemas import TestNumberCreate, TestNumberPatch
from lockus.security.audit import deny
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/test-numbers", tags=["test-numbers"])


def authorize(actor: Principal, db: Database) -> None:
    if actor.user.role != "super_admin" and (
        actor.user.role != "admin" or not actor.user.can_use_test_mode
    ):
        deny(db, actor.user)


@router.get("")
def list_numbers(
    actor: Authenticated,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, object]:
    authorize(actor, db)
    return queries.numbers(db, context.tenant_id, cursor, limit)


@router.post("", status_code=201)
def create(
    data: TestNumberCreate, actor: Authenticated, db: Database, context: TenantScope
) -> dict[str, object]:
    authorize(actor, db)
    return queries.create_number(db, context.tenant_id, actor.user.id, data)


@router.patch("/{identifier}")
def patch(
    identifier: UUID,
    data: TestNumberPatch,
    actor: Authenticated,
    db: Database,
    context: TenantScope,
) -> dict[str, object]:
    authorize(actor, db)
    return queries.patch_number(db, context.tenant_id, identifier, data)


@router.delete("/{identifier}", status_code=204)
def delete(identifier: UUID, actor: Authenticated, db: Database, context: TenantScope) -> None:
    authorize(actor, db)
    queries.delete_number(db, context.tenant_id, identifier)
