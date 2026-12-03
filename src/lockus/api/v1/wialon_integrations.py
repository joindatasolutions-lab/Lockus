"""Admin-only Wialon integration endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from lockus.api.deps import Database, TenantScope
from lockus.core.config import get_settings
from lockus.domain import wialon_integrations as domain
from lockus.domain import wialon_users
from lockus.domain.clients.schemas import Page
from lockus.integrations.wialon.client import HttpWialonClient
from lockus.integrations.wialon.discovery import discovery
from lockus.integrations.wialon.fake import FakeWialonClient
from lockus.integrations.wialon.sync import sync_units
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1", tags=["wialon"])
Admin = Annotated[Principal, Depends(require_role("admin"))]


@router.get("/wialon-integrations")
def list_integrations(
    actor: Admin,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> Page[domain.IntegrationView]:
    rows, next_cursor = domain.list_integrations(db, context, cursor, limit)
    return Page(
        items=[domain.IntegrationView.model_validate(row) for row in rows], next_cursor=next_cursor
    )


@router.post("/wialon-integrations", status_code=201)
def create_integration(
    data: domain.IntegrationCreate, actor: Admin, db: Database, context: TenantScope
) -> domain.IntegrationView:
    return domain.IntegrationView.model_validate(domain.create(db, context, data))


@router.patch("/wialon-integrations/{identifier}")
def update_integration(
    identifier: UUID,
    data: domain.IntegrationPatch,
    actor: Admin,
    db: Database,
    context: TenantScope,
) -> domain.IntegrationView:
    return domain.IntegrationView.model_validate(domain.update(db, context, identifier, data))


@router.post("/wialon-integrations/{identifier}/discovery")
def discover(
    identifier: UUID, actor: Admin, db: Database, context: TenantScope
) -> domain.IntegrationView:
    integration = domain.get(db, context, identifier)
    db.expunge(integration)
    db.commit()
    client = (
        FakeWialonClient()
        if get_settings().WIALON_MODE == "fake"
        else HttpWialonClient(integration.base_url, integration.secret_ref)
    )
    try:
        discovery(db, integration, client)
        sync_units(db, integration.id)
    finally:
        if isinstance(client, HttpWialonClient):
            client.close()
    return domain.IntegrationView.model_validate(integration)


@router.patch("/wialon-accounts/{identifier}")
def update_account(
    identifier: UUID, data: domain.AccountPatch, actor: Admin, db: Database, context: TenantScope
) -> domain.AccountView:
    return domain.AccountView.model_validate(domain.update_account(db, context, identifier, data))


@router.get("/wialon-users")
def list_users(
    actor: Admin,
    db: Database,
    context: TenantScope,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> Page[wialon_users.WialonUserView]:
    return wialon_users.list_users(db, context, cursor, limit)


@router.patch("/wialon-users/{identifier}")
def associate_user(
    identifier: UUID,
    data: wialon_users.WialonUserPatch,
    actor: Admin,
    db: Database,
    context: TenantScope,
) -> wialon_users.WialonUserView:
    return wialon_users.WialonUserView.model_validate(
        wialon_users.associate(db, context, identifier, data.customer_id)
    )
