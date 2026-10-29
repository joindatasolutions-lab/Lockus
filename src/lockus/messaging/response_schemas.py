"""Response contracts for tenant messaging resources."""

from uuid import UUID

from pydantic import BaseModel

from lockus.domain.response_types import ApiDateTime


class RuleView(BaseModel):
    id: UUID
    customer_id: UUID
    name: str
    event_type: str
    template_id: UUID
    unit_ids: list[UUID] | None
    param_bindings: list[str]
    stale_after_seconds: int
    cooldown_seconds: int
    is_active: bool
    created_at: ApiDateTime
    updated_at: ApiDateTime


class TemplateView(BaseModel):
    id: UUID
    name: str
    meta_template_name: str
    language: str
    category: str
    status: str
    body_preview: str
    param_names: list[str]
    created_at: ApiDateTime
    updated_at: ApiDateTime


class TestNumberView(BaseModel):
    id: UUID
    phone_e164: str
    label: str | None
    is_active: bool
    created_at: ApiDateTime


class MessageView(BaseModel):
    id: UUID
    customer_id: UUID | None
    contact_id: UUID
    kind: str
    category: str
    status: str
    failure_code: str | None
    wamid: str | None
    created_at: ApiDateTime
    sent_at: ApiDateTime | None
    delivered_at: ApiDateTime | None
    read_at: ApiDateTime | None
    phone_e164: str
    body_rendered: str | None = None


class ConversationView(BaseModel):
    id: UUID
    contact_id: UUID
    status: str
    last_inbound_at: ApiDateTime | None
    window_expires_at: ApiDateTime | None
    needs_human: bool
    created_at: ApiDateTime


class ConversationMessageView(BaseModel):
    id: UUID
    wamid: str | None
    kind: str
    body: str | None
    at: ApiDateTime
    direction: str
