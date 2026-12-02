"""Inventario y asignaciones de unidades; no contiene SQL ni adaptador Wialon."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.domain.clients import assignments, units
from lockus.domain.clients.schemas import (
    AssignmentClose,
    AssignmentCreate,
    AssignmentView,
    Page,
    UnitPatch,
    UnitView,
)
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1", tags=["units"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]
Writer = Annotated[Principal, Depends(require_role("admin", "operator", "super_admin"))]


@router.get("/units")
def list_units(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
    q: str | None = Query(None, max_length=500),
    customer_id: UUID | None = None,
    search: str | None = Query(None, max_length=500),
    unassigned: bool = False,
) -> Page[UnitView]:
    rows, next_cursor = units.list_units(
        db, context, cursor, limit, q, customer_id, search=search, unassigned=unassigned
    )
    return Page(items=rows, next_cursor=next_cursor)


@router.get("/units/{unit_id}")
def get_unit(unit_id: UUID, actor: Reader, db: Database, context: TenantScope) -> UnitView:
    return units.view(db, context, unit_id)


@router.patch("/units/{unit_id}")
def patch_unit(
    unit_id: UUID,
    data: UnitPatch,
    actor: Writer,
    db: Database,
    context: TenantScope,
) -> UnitView:
    units.update(db, context, unit_id, data)
    return units.view(db, context, unit_id)


@router.get("/units/{unit_id}/assignments")
def list_assignments(
    unit_id: UUID,
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> Page[AssignmentView]:
    rows, next_cursor = assignments.history(db, context, unit_id, cursor, limit)
    return Page(items=rows, next_cursor=next_cursor)


@router.post("/units/{unit_id}/assignments", status_code=201)
def assign_unit(
    unit_id: UUID,
    data: AssignmentCreate,
    actor: Writer,
    db: Database,
    context: TenantScope,
) -> AssignmentView:
    return AssignmentView.model_validate(
        assignments.create(db, context, unit_id, actor.user.id, data)
    )


@router.post("/assignments/{assignment_id}/close")
def close_assignment(
    assignment_id: UUID,
    actor: Writer,
    db: Database,
    context: TenantScope,
    data: AssignmentClose | None = None,
) -> AssignmentView:
    return AssignmentView.model_validate(
        assignments.close(db, context, assignment_id, data or AssignmentClose())
    )
