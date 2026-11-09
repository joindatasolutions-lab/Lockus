"""Estado administrativo y cierre de sesiones; nunca devuelve el numero completo."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.core.logging import mask_phone
from lockus.db.models.core import User
from lockus.db.models.customers import Contact
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.domain.clients.common import find
from lockus.domain.whatsapp_access.credentials import current_credential, suggest_username
from lockus.domain.whatsapp_access.schemas import AccessStatus, ActiveSessionView, CredentialView
from lockus.security.audit import audit
from lockus.security.rbac import TenantContext


def status(db: Session, context: TenantContext, contact_id: UUID) -> AccessStatus:
    contact = find(db, context, Contact, contact_id)
    now = datetime.now(UTC)
    credential = current_credential(db, context, contact_id, now=now)
    session = db.scalar(
        select(WhatsAppSession).where(
            WhatsAppSession.tenant_id == context.tenant_id,
            WhatsAppSession.contact_id == contact_id,
            WhatsAppSession.revoked_at.is_(None),
            WhatsAppSession.expires_at > now,
        )
    )
    return AccessStatus(
        credential_status="valid" if credential else "missing",
        credential=CredentialView(username=credential.username, expires_at=credential.expires_at)
        if credential
        else None,
        session=ActiveSessionView(
            started_at=session.started_at,
            expires_at=session.expires_at,
            masked_phone=mask_phone(session.phone_e164),
        )
        if session
        else None,
        suggested_username=suggest_username(contact.full_name),
    )


def close_session(db: Session, context: TenantContext, actor: User, contact_id: UUID) -> None:
    find(db, context, Contact, contact_id, for_update=True)
    rows = db.scalars(
        select(WhatsAppSession)
        .where(
            WhatsAppSession.tenant_id == context.tenant_id,
            WhatsAppSession.contact_id == contact_id,
            WhatsAppSession.revoked_at.is_(None),
        )
        .with_for_update()
    )
    for row in rows:
        row.revoked_at = datetime.now(UTC)
        row.revoked_by = actor.id
    audit(
        db,
        actor,
        "acceso_whatsapp.sesion_cerrada",
        tenant_id=context.tenant_id,
        entity_id=str(contact_id),
    )
    db.flush()
