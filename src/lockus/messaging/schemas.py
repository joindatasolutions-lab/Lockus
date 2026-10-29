"""Validated messaging API inputs."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TemplateCreate(Input):
    name: str = Field(min_length=1, max_length=500)
    meta_template_name: str = Field(min_length=1, max_length=500)
    language: str = "es_MX"
    category: Literal["utility", "marketing", "authentication"]
    body_preview: str
    param_names: list[str] = Field(default_factory=list)


class TemplatePatch(Input):
    name: str | None = Field(None, min_length=1, max_length=500)
    meta_template_name: str | None = Field(None, min_length=1, max_length=500)
    language: str | None = None
    category: Literal["utility", "marketing", "authentication"] | None = None
    body_preview: str | None = None
    param_names: list[str] | None = None


class TemplateStatus(Input):
    status: Literal["pending", "approved", "rejected", "disabled"]


class RuleCreate(Input):
    customer_id: UUID
    name: str = Field(min_length=1, max_length=500)
    event_type: str = Field(min_length=1, max_length=500)
    template_id: UUID
    unit_ids: list[UUID] | None = None
    param_bindings: list[str] = Field(default_factory=list)
    stale_after_seconds: int = Field(default=1800, ge=60, le=86400)
    cooldown_seconds: int = Field(default=0, ge=0)
    is_active: bool = True
    recipient_contact_ids: list[UUID] = Field(default_factory=list)


class RulePatch(Input):
    name: str | None = Field(None, min_length=1, max_length=500)
    event_type: str | None = Field(None, min_length=1, max_length=500)
    template_id: UUID | None = None
    unit_ids: list[UUID] | None = None
    param_bindings: list[str] | None = None
    stale_after_seconds: int | None = Field(None, ge=60, le=86400)
    cooldown_seconds: int | None = Field(None, ge=0)
    is_active: bool | None = None


class Recipients(Input):
    contact_ids: list[UUID]


class TestNumberCreate(Input):
    phone_e164: str = Field(pattern=r"^\+[1-9][0-9]{7,14}$")
    label: str | None = None


class TestNumberPatch(Input):
    label: str | None = None
    is_active: bool | None = None
