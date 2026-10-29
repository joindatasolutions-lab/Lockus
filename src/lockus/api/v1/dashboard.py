"""Resumen del tenant autenticado sin datos monetarios."""

from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from lockus.api.deps import Database, TenantScope
from lockus.finops.reports import dashboard_summary
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer"))]


class DashboardBudget(BaseModel):
    id: UUID
    metric: str
    period: str
    limit_value: Decimal
    consumed: Decimal


class DashboardSummary(BaseModel):
    messages_today: int
    failed_today: int
    dead: int
    messages_consumed_month: Decimal
    budgets: list[DashboardBudget]
    health: str
    events_24h: int


@router.get("/summary", response_model=DashboardSummary)
def summary(actor: Reader, db: Database, context: TenantScope) -> object:
    return dashboard_summary(db, context.tenant_id)
