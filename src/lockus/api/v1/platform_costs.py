"""Super-admin platform consumption and infrastructure expenses."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from lockus.api.deps import Database
from lockus.core.problems import Problem
from lockus.finops import platform_reports
from lockus.finops.response_schemas import InfraCostView, PlatformCostsView
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/platform", tags=["platform-costs"])
Admin = Annotated[Principal, Depends(require_role("super_admin"))]


class InfraInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    period_month: date
    service: Literal[
        "cloud_run",
        "cloud_sql",
        "pubsub",
        "scheduler",
        "secret_manager",
        "logging",
        "artifact_registry",
        "other",
    ]
    amount_usd: Decimal = Field(ge=0, max_digits=14, decimal_places=6)
    source: Literal["manual", "csv"]
    note: str | None = Field(default=None, max_length=1000)


@router.get("/costs", response_model=PlatformCostsView, response_model_exclude_unset=True)
def costs(actor: Admin, db: Database) -> object:
    return platform_reports.costs(db)


@router.post(
    "/infra-costs", status_code=201, response_model=InfraCostView, response_model_exclude_unset=True
)
def add_cost(data: InfraInput, actor: Admin, db: Database) -> object:
    if data.period_month.day != 1:
        raise Problem(422, "validation_error")
    return platform_reports.add_infra(db, data.model_dump(), actor.user.id)
