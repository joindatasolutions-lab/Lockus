"""Tenant-scoped customer resolution and administration for Wialon identities."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.customers import Customer
from lockus.db.models.wialon_access import WialonUser
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor
from lockus.domain.clients.schemas import Page
from lockus.security.rbac import TenantContext


class WialonUserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    external_id: str
    name: str
    account_external_id: str
    customer_id: UUID | None
    customer_name: str | None = None
    last_rejection_reason: str | None = None
    created_at: datetime


class WialonUserPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_id: UUID | None


def list_users(
    db: Session, context: TenantContext, cursor: str | None, limit: int
) -> Page[WialonUserView]:
    query = (
        select(WialonUser, Customer.name)
        .outerjoin(
            Customer,
            (Customer.tenant_id == WialonUser.tenant_id) & (Customer.id == WialonUser.customer_id),
        )
        .where(WialonUser.tenant_id == context.tenant_id)
    )
    if cursor:
        query = query.where(tuple_(WialonUser.created_at, WialonUser.id) < decode_cursor(cursor))
    rows = (
        db.execute(
            query.order_by(WialonUser.created_at.desc(), WialonUser.id.desc()).limit(limit + 1)
        )
        .tuples()
        .all()
    )
    last = rows[limit - 1][0] if len(rows) > limit else None
    return Page(
        items=[
            WialonUserView.model_validate(row).model_copy(update={"customer_name": name})
            for row, name in rows[:limit]
        ],
        next_cursor=encode_cursor(last.created_at, last.id) if last is not None else None,
    )


def associate(
    db: Session, context: TenantContext, identifier: UUID, customer_id: UUID | None
) -> WialonUser:
    row = db.scalar(
        select(WialonUser).where(
            WialonUser.tenant_id == context.tenant_id, WialonUser.id == identifier
        )
    )
    if row is None:
        raise Problem(404, "not_found")
    if (
        customer_id is not None
        and db.scalar(
            select(Customer.id).where(
                Customer.tenant_id == context.tenant_id,
                Customer.id == customer_id,
                Customer.status == "active",
            )
        )
        is None
    ):
        raise Problem(404, "not_found")
    row.customer_id = customer_id
    db.flush()
    return row
