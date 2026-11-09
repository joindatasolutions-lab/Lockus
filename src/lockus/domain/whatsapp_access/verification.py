"""Verificacion Argon2id, sin descifrar, y bloqueo temporal por credencial."""

import hmac
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.models.customers import Contact
from lockus.db.models.whatsapp_access import WhatsAppCredential
from lockus.domain.clients.common import find
from lockus.domain.whatsapp_access.credentials import has_consent
from lockus.security.passwords import verify_password
from lockus.security.rbac import TenantContext


def verify_credential(
    db: Session,
    context: TenantContext,
    username: str,
    password: str,
    *,
    now: datetime | None = None,
) -> Contact | None:
    """El llamador confirma la transaccion aun al fallar para conservar los contadores."""
    at = now or datetime.now(UTC)
    # Match administrative operations' lock order: contact, then credential/session.
    db.scalar(
        select(Contact.id)
        .join(
            WhatsAppCredential,
            (WhatsAppCredential.tenant_id == Contact.tenant_id)
            & (WhatsAppCredential.contact_id == Contact.id),
        )
        .where(
            WhatsAppCredential.tenant_id == context.tenant_id,
            WhatsAppCredential.username == username,
            WhatsAppCredential.revoked_at.is_(None),
        )
        .with_for_update(of=Contact)
    )
    row = db.scalar(
        select(WhatsAppCredential)
        .where(
            WhatsAppCredential.tenant_id == context.tenant_id,
            WhatsAppCredential.username == username,
            WhatsAppCredential.revoked_at.is_(None),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    # verify_password(None, ...) ejecuta Argon2id contra el hash falso existente.
    valid_password = verify_password(row.password_hash if row else None, password)
    valid_username = hmac.compare_digest(
        (row.username if row else "").encode("utf-8"), username.encode("utf-8")
    )
    if row is None or row.expires_at <= at:
        return None
    if row.locked_until is not None:
        if row.locked_until > at:
            return None
        row.locked_until = None
        row.failures = 0
    contact = find(db, context, Contact, row.contact_id)
    consent = has_consent(db, context, row.contact_id, now=at)
    if valid_password and valid_username and contact.status == "active" and consent:
        row.failures = 0
        row.last_used_at = at
        db.flush()
        return contact
    row.failures += 1
    if row.failures >= 10:
        row.locked_until = at + timedelta(minutes=30)
    db.flush()
    return None
