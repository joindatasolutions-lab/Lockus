"""Tenant-scoped Wialon inventory administration."""

from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Customer
from lockus.db.models.wialon import WialonAccount, WialonIntegration
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor
from lockus.security.rbac import TenantContext

REF = r"^[A-Z][A-Z0-9_]{2,63}$"
MAPPING_FIELDS = frozenset(
    {
        "unit_id",
        "unit_name",
        "event_type",
        "occurred_at",
        "lat",
        "lon",
        "speed_kmh",
        "address",
        "geofence",
        "event_id",
        "_timezone",
        "_time_format",
    }
)


def validate_mapping(value: dict[str, object] | None) -> dict[str, object] | None:
    if value is None:
        return value
    if any(
        key not in MAPPING_FIELDS or not isinstance(item, str) or not item
        for key, item in value.items()
    ):
        raise ValueError("Invalid field mapping")
    try:
        ZoneInfo(str(value.get("_timezone", "UTC")))
    except ValueError, ZoneInfoNotFoundError:
        raise ValueError("Invalid mapping timezone") from None
    return value


def validate_url(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Invalid Wialon base URL")
    try:
        _ = parsed.port
    except ValueError:
        raise ValueError("Invalid Wialon base URL") from None
    return value


class IntegrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=500)
    base_url: str = Field(pattern=r"^https://[^/\s?#]+(?:[/:?#][^\s]*)?$")
    secret_ref: str = Field(pattern=REF)
    webhook_secret_ref: str = Field(pattern=REF)
    field_mapping: dict[str, object] = Field(default_factory=dict)
    status: Literal["active", "paused"] = "active"

    _validate_url = field_validator("base_url")(validate_url)
    _validate_mapping = field_validator("field_mapping")(validate_mapping)


class IntegrationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=500)
    base_url: str | None = Field(default=None, pattern=r"^https://[^/\s?#]+(?:[/:?#][^\s]*)?$")
    secret_ref: str | None = Field(default=None, pattern=REF)
    webhook_secret_ref: str | None = Field(default=None, pattern=REF)
    field_mapping: dict[str, object] | None = None
    status: Literal["active", "paused"] | None = None

    _validate_mapping = field_validator("field_mapping")(validate_mapping)

    @field_validator("base_url")
    @classmethod
    def valid_url(cls, value: str | None) -> str | None:
        return validate_url(value) if value is not None else None


class IntegrationView(IntegrationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: UUID


class AccountPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["confirmed", "ignored"] | None = None
    customer_id: UUID | None = None


class AccountView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    integration_id: UUID
    external_id: str
    name: str | None
    status: str
    customer_id: UUID | None


def get(db: Session, context: TenantContext, identifier: UUID) -> WialonIntegration:
    row = db.scalar(
        select(WialonIntegration).where(
            WialonIntegration.tenant_id == context.tenant_id, WialonIntegration.id == identifier
        )
    )
    if row is None:
        raise Problem(404, "not_found")
    return row


def list_integrations(
    db: Session, context: TenantContext, cursor: str | None, limit: int
) -> tuple[list[WialonIntegration], str | None]:
    query = select(WialonIntegration).where(WialonIntegration.tenant_id == context.tenant_id)
    if cursor:
        query = query.where(
            tuple_(WialonIntegration.created_at, WialonIntegration.id) < decode_cursor(cursor)
        )
    rows = list(
        db.scalars(
            query.order_by(WialonIntegration.created_at.desc(), WialonIntegration.id.desc()).limit(
                limit + 1
            )
        )
    )
    more = len(rows) > limit
    rows = rows[:limit]
    return rows, encode_cursor(rows[-1].created_at, rows[-1].id) if more else None


def create(db: Session, context: TenantContext, data: IntegrationCreate) -> WialonIntegration:
    row = WialonIntegration(tenant_id=context.tenant_id, **data.model_dump())
    db.add(row)
    db.flush()
    return row


def update(
    db: Session, context: TenantContext, identifier: UUID, data: IntegrationPatch
) -> WialonIntegration:
    row = get(db, context, identifier)
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is None:
            raise Problem(422, "validation_error")
        setattr(row, key, value)
    db.flush()
    return row


def update_account(
    db: Session, context: TenantContext, identifier: UUID, data: AccountPatch
) -> WialonAccount:
    row = db.scalar(
        select(WialonAccount)
        .where(WialonAccount.tenant_id == context.tenant_id, WialonAccount.id == identifier)
        .with_for_update()
    )
    if row is None:
        raise Problem(404, "not_found")
    if "status" in data.model_fields_set and data.status is None:
        raise Problem(422, "validation_error")
    if data.status is not None and row.status != "observed":
        raise Problem(409, "invalid_transition")
    if (
        data.customer_id is not None
        and db.scalar(
            select(Customer.id).where(
                Customer.tenant_id == context.tenant_id, Customer.id == data.customer_id
            )
        )
        is None
    ):
        raise Problem(404, "not_found")
    if data.status is not None:
        row.status = data.status
    if "customer_id" in data.model_fields_set:
        row.customer_id = data.customer_id
    db.flush()
    return row
