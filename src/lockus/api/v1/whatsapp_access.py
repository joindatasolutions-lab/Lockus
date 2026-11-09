"""Administracion de credenciales y sesiones de contactos por WhatsApp."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from lockus.api.deps import Database, TenantScope
from lockus.domain.whatsapp_access import administration, credentials
from lockus.domain.whatsapp_access.schemas import (
    AccessStatus,
    CredentialCreate,
    CredentialView,
    PasswordView,
)
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/contacts/{contact_id}/whatsapp-access", tags=["whatsapp-access"])
Manager = Annotated[Principal, Depends(require_role("admin", "super_admin"))]


@router.get("")
def get_status(
    contact_id: UUID, actor: Manager, db: Database, context: TenantScope
) -> AccessStatus:
    return administration.status(db, context, contact_id)


@router.post("/credential", status_code=201)
def generate_credential(
    contact_id: UUID, data: CredentialCreate, actor: Manager, db: Database, context: TenantScope
) -> CredentialView:
    return credentials.generate(db, context, actor.user, contact_id, data.username)


@router.get("/password")
def reveal_credential(
    contact_id: UUID, actor: Manager, db: Database, context: TenantScope, response: Response
) -> PasswordView:
    response.headers["Cache-Control"] = "no-store"
    return credentials.reveal(db, context, actor.user, contact_id)


@router.delete("/credential", status_code=204)
def revoke_credential(contact_id: UUID, actor: Manager, db: Database, context: TenantScope) -> None:
    credentials.revoke(db, context, actor.user, contact_id)


@router.delete("/session", status_code=204)
def close_session(contact_id: UUID, actor: Manager, db: Database, context: TenantScope) -> None:
    administration.close_session(db, context, actor.user, contact_id)
