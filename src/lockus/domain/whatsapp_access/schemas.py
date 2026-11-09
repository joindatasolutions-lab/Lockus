"""Contratos de administracion sin exponer secretos en el estado."""

from typing import Literal

from pydantic import BaseModel, Field

from lockus.domain.response_types import ApiDateTime


class CredentialCreate(BaseModel):
    username: str = Field(pattern=r"^[a-z0-9._-]{3,30}$")


class CredentialView(BaseModel):
    username: str
    expires_at: ApiDateTime


class PasswordView(CredentialView):
    password: str = Field(repr=False)
    access_text: str = Field(repr=False)
    whatsapp_url: str | None = Field(repr=False)


class ActiveSessionView(BaseModel):
    started_at: ApiDateTime
    expires_at: ApiDateTime
    masked_phone: str


class AccessStatus(BaseModel):
    credential_status: Literal["missing", "valid"]
    credential: CredentialView | None
    session: ActiveSessionView | None
    suggested_username: str
