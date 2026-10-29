"""Platform-scoped budgets, restricted to the super-admin."""

from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from lockus.api.deps import Database
from lockus.core.problems import Problem
from lockus.db.models.finops import Budget
from lockus.finops import budget_admin
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/platform/budgets", tags=["platform-budgets"])
Admin = Annotated[Principal, Depends(require_role("super_admin"))]


class PlatformBudgetInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: Literal["messages", "ai_calls", "ai_cost_usd", "estimated_cost_usd"]
    period: Literal["day", "month"]
    limit_value: Decimal = Field(gt=0, max_digits=14, decimal_places=6)
    action: Literal["alert", "block"]
    is_active: bool = True


class PlatformBudgetPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limit_value: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=6)
    action: Literal["alert", "block"] | None = None
    is_active: bool | None = None


def view(row: Budget) -> dict[str, object]:
    return {
        "id": row.id,
        "scope_type": row.scope_type,
        "metric": row.metric,
        "period": row.period,
        "limit_value": row.limit_value,
        "action": row.action,
        "is_active": row.is_active,
        "notified_period": row.notified_period,
    }


@router.get("")
def list_budgets(
    actor: Admin,
    db: Database,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> dict[str, object]:
    rows, next_cursor = budget_admin.list_platform(db, cursor, limit)
    return {"items": [view(row) for row in rows], "next_cursor": next_cursor}


@router.post("", status_code=201)
def create_budget(data: PlatformBudgetInput, actor: Admin, db: Database) -> dict[str, object]:
    return view(budget_admin.create_platform(db, data.model_dump(), actor.user.id))


@router.patch("/{identifier}")
def patch_budget(
    identifier: UUID, data: PlatformBudgetPatch, actor: Admin, db: Database
) -> dict[str, object]:
    values = data.model_dump(exclude_unset=True)
    if any(value is None for value in values.values()):
        raise Problem(422, "validation_error")
    return view(budget_admin.edit_budget(db, budget_admin.get_platform(db, identifier), values))


@router.delete("/{identifier}", status_code=204)
def delete_budget(identifier: UUID, actor: Admin, db: Database) -> None:
    budget_admin.delete_budget(db, budget_admin.get_platform(db, identifier))
