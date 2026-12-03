"""Contratos de entrada/salida, independientes de FastAPI."""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

type Status = Literal["active", "inactive"]
type ContactStatus = Literal["active", "blocked"]
type Decision = Literal["opt_in", "opt_out"]
type Source = Literal["web_form", "whatsapp_reply", "admin_import", "customer_contract"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CustomerCreate(Input):
    name: str = Field(min_length=1, max_length=500)
    legal_name: str | None = None
    external_ref: str | None = None
    status: Status = "active"
    notes: str | None = None


class CustomerPatch(Input):
    name: str | None = Field(None, min_length=1, max_length=500)
    legal_name: str | None = None
    external_ref: str | None = None
    status: Status | None = None
    notes: str | None = None


class ContactCreate(Input):
    full_name: str = Field(min_length=1, max_length=500)
    phone_e164: str = Field(pattern=r"^\+[1-9][0-9]{7,14}$")
    status: ContactStatus = "active"


class ContactPatch(Input):
    full_name: str | None = Field(None, min_length=1, max_length=500)
    phone_e164: str | None = Field(None, pattern=r"^\+[1-9][0-9]{7,14}$")
    status: ContactStatus | None = None


class ContactLink(Input):
    contact_id: UUID
    relationship: str | None = None


class ConsentCreate(Input):
    decision: Decision
    source: Source
    evidence: str | None = None
    occurred_at: AwareDatetime


class UnitPatch(Input):
    alias: str | None = None
    plate: str | None = None


class AssignmentCreate(Input):
    customer_id: UUID
    valid_from: AwareDatetime
    valid_to: AwareDatetime | None = None

    @model_validator(mode="after")
    def valid_window(self) -> Self:
        if self.valid_to is not None and self.valid_to <= self.valid_from:
            raise ValueError("Invalid window")
        return self


class AssignmentClose(Input):
    valid_to: AwareDatetime | None = None


class GrantCreate(Input):
    contact_id: UUID
    unit_id: UUID
    valid_until: AwareDatetime | None = None


class View(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CustomerView(View):
    id: UUID
    name: str
    legal_name: str | None
    external_ref: str | None
    status: str
    notes: str | None
    created_at: datetime
    updated_at: datetime


class ContactView(View):
    id: UUID
    full_name: str
    phone_e164: str
    status: str
    current_consent: Decision | None = None
    created_at: datetime
    updated_at: datetime


class LinkView(View):
    customer_id: UUID
    contact_id: UUID
    relationship: str | None
    created_at: datetime


class ConsentView(View):
    id: UUID
    contact_id: UUID
    decision: Decision
    source: Source | Literal["wialon_login"]
    evidence: str | None
    occurred_at: datetime
    recorded_by: UUID | None
    created_at: datetime


class CurrentCustomer(View):
    id: UUID
    name: str


class UnitView(View):
    id: UUID
    integration_id: UUID
    resource_id: UUID | None
    external_id: str
    name: str
    alias: str | None
    plate: str | None
    status: str
    last_seen_at: datetime | None
    last_synced_at: datetime | None
    created_at: datetime
    updated_at: datetime
    current_customer: CurrentCustomer | None = None


class AssignmentView(View):
    id: UUID
    unit_id: UUID
    customer_id: UUID
    customer_name: str | None = None
    valid_from: datetime
    valid_to: datetime | None
    created_by: UUID | None
    created_at: datetime


class GrantView(View):
    id: UUID
    contact_id: UUID
    unit_id: UUID
    granted_by: UUID | None
    valid_from: datetime
    valid_until: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None
