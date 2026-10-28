"""Contratos de entrada y salida de cuentas; sin dependencias HTTP."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from lockus.security.passwords import MIN_PASSWORD_LENGTH

type Password = Annotated[str, Field(min_length=MIN_PASSWORD_LENGTH)]
type TenantRole = Literal["admin", "operator", "viewer"]
type Email = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254)]


class Login(BaseModel):
    email: Email
    password: Password = Field(repr=False)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        if "@" not in value or any(char.isspace() for char in value):
            raise ValueError("Email invalido")
        return value.lower()


class ChangePassword(BaseModel):
    current_password: Password = Field(repr=False)
    new_password: Password = Field(repr=False)


class UserCreate(BaseModel):
    email: Email
    display_name: str = Field(min_length=1, max_length=200)
    role: TenantRole = "viewer"
    password: Password | None = Field(default=None, repr=False)
    can_use_test_mode: bool = False

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return Login.normalize_email(value)


class UserPatch(BaseModel):
    role: TenantRole | None = None
    is_active: bool | None = None
    can_use_test_mode: bool | None = None
    display_name: str | None = Field(default=None, min_length=1, max_length=200)


class PasswordReset(BaseModel):
    password: Password | None = Field(default=None, repr=False)


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    tenant_id: UUID | None
    email: str
    display_name: str
    role: str
    is_active: bool
    can_use_test_mode: bool
    must_change_password: bool


class TenantCreate(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,38}$")
    name: str = Field(min_length=1, max_length=200)
    default_timezone: str = "America/Mexico_City"


class TenantPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    status: Literal["active", "suspended"] | None = None
    meta_waba_id: str | None = None
    meta_phone_number_id: str | None = None


class TestMode(BaseModel):
    test_mode: bool


class GrantCreate(BaseModel):
    tenant_id: UUID
    reason: str = Field(min_length=10, max_length=2000)
    minutes: int = Field(ge=1, le=60)

    @field_validator("reason")
    @classmethod
    def reason_length(cls, value: str) -> str:
        if len(value.strip()) < 10:
            raise ValueError("Motivo demasiado corto")
        return value.strip()
