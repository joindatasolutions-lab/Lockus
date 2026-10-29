"""Response contracts for accounts and temporary access."""

from uuid import UUID

from pydantic import BaseModel

from lockus.domain.accounts.schemas import UserView
from lockus.domain.response_types import ApiDateTime


class TenantView(BaseModel):
    id: UUID
    slug: str
    name: str
    status: str
    test_mode: bool
    default_timezone: str
    meta_waba_id: str | None
    meta_phone_number_id: str | None


class BreakGlassView(BaseModel):
    id: UUID
    tenant_id: UUID
    granted_to_user_id: UUID
    reason: str
    created_at: ApiDateTime
    expires_at: ApiDateTime
    revoked_at: ApiDateTime | None


class CreatedUserView(BaseModel):
    user: UserView
    temporary_password: str
