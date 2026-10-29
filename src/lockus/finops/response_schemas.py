"""Response contracts for budgets, rates and usage reports."""

from datetime import date
from uuid import UUID

from pydantic import BaseModel

from lockus.domain.response_types import Page


class BudgetView(BaseModel):
    id: UUID
    customer_id: UUID | None
    scope_type: str
    metric: str
    period: str
    limit_value: float
    action: str
    is_active: bool
    notified_period: date | None


class PlatformBudgetView(BaseModel):
    id: UUID
    scope_type: str
    metric: str
    period: str
    limit_value: float
    action: str
    is_active: bool
    notified_period: date | None


class RateView(BaseModel):
    id: UUID
    provider: str
    key: str
    country: str
    unit: str
    component: str
    price_usd: float | None
    status: str
    effective_from: date
    effective_to: date | None
    source_url: str
    verified_at: date


class RateImportView(BaseModel):
    items: list[RateView]


class InfraCostView(BaseModel):
    id: UUID
    period_month: date
    service: str
    amount_usd: float
    source: str
    note: str | None


class PlatformUsageCost(BaseModel):
    kind: str
    cost_estimated_usd: float | None


class PlatformInfraCost(BaseModel):
    service: str
    cost_usd: float | None


class PlatformCostsView(BaseModel):
    usage: list[PlatformUsageCost]
    infrastructure: list[PlatformInfraCost]


class UsageItem(BaseModel):
    date: date
    kind: str
    category: str
    direction: str
    quantity: float


class UsageCostItem(UsageItem):
    cost_estimated_usd: float | None
    cost_status: str


class CustomerUsageView(BaseModel):
    customer_id: UUID
    items: list[UsageCostItem | UsageItem]


class UsageCustomerView(BaseModel):
    customer_id: UUID
    name: str
    usage: list[UsageCostItem | UsageItem]


class CustomerSummaryView(BaseModel):
    contacts: int
    units: int
    usage: list[UsageCostItem | UsageItem]


class UsagePage(Page[UsageCustomerView]):
    pass
