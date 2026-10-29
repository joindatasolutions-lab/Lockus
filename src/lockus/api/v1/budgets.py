"""Tenant budget endpoints."""

from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from lockus.api.deps import Database, TenantScope
from lockus.core.problems import Problem
from lockus.db.models.finops import Budget
from lockus.domain.response_types import Page
from lockus.finops import budget_admin
from lockus.finops.response_schemas import BudgetView
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/budgets", tags=["budgets"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]
Writer = Annotated[Principal, Depends(require_role("admin", "super_admin"))]
Metric = Literal["messages", "ai_calls", "ai_cost_usd", "estimated_cost_usd"]


class BudgetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_id: UUID | None = None
    metric: Metric
    period: Literal["day", "month"]
    limit_value: Decimal = Field(gt=0, max_digits=14, decimal_places=6)
    action: Literal["alert", "block"]
    is_active: bool = True


class BudgetPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit_value: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=6)
    action: Literal["alert", "block"] | None = None
    is_active: bool | None = None


def view(row: Budget) -> dict[str, object]:
    return {
        "id": row.id,
        "customer_id": row.customer_id,
        "scope_type": row.scope_type,
        "metric": row.metric,
        "period": row.period,
        "limit_value": row.limit_value,
        "action": row.action,
        "is_active": row.is_active,
        "notified_period": row.notified_period,
    }


@router.get("", response_model=Page[BudgetView], response_model_exclude_unset=True)
def list_budgets(
    actor: Reader,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> object:
    rows, next_cursor = budget_admin.list_budgets(
        db, context.tenant_id, actor.user.role == "super_admin", cursor, limit
    )
    return {"items": [view(row) for row in rows], "next_cursor": next_cursor}


@router.post("", status_code=201, response_model=BudgetView, response_model_exclude_unset=True)
def create(data: BudgetCreate, actor: Writer, db: Database, context: TenantScope) -> object:
    if actor.user.role != "super_admin" and data.metric not in ("messages", "ai_calls"):
        raise Problem(403, "forbidden")
    return view(budget_admin.create_budget(db, context.tenant_id, data.model_dump(), actor.user.id))


@router.patch("/{identifier}", response_model=BudgetView, response_model_exclude_unset=True)
def patch(
    identifier: UUID, data: BudgetPatch, actor: Writer, db: Database, context: TenantScope
) -> object:
    values = data.model_dump(exclude_unset=True)
    if any(value is None for value in values.values()):
        raise Problem(422, "validation_error")
    row = budget_admin.get_budget(
        db, context.tenant_id, identifier, actor.user.role == "super_admin"
    )
    return view(budget_admin.edit_budget(db, row, values))


@router.delete("/{identifier}", status_code=204)
def delete(identifier: UUID, actor: Writer, db: Database, context: TenantScope) -> None:
    row = budget_admin.get_budget(
        db, context.tenant_id, identifier, actor.user.role == "super_admin"
    )
    budget_admin.delete_budget(db, row)
