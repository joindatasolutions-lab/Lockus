"""Semilla de acceso ficticio; recibe configuracion sin leer archivos dotenv."""

import argparse
from datetime import UTC, datetime, timedelta

from cryptography.fernet import Fernet
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from lockus.core.config import Settings
from lockus.db.models.core import User
from lockus.db.models.customers import ConsentRecord, Contact
from lockus.db.models.whatsapp_access import WhatsAppCredential, WhatsAppSession
from lockus.domain.clients.contacts import current_consent
from lockus.domain.whatsapp_access.credentials import current_credential, generate_password
from lockus.security.passwords import hash_password
from lockus.security.rbac import TenantContext


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """El descubridor del CLI carga este apoyo; seed-dev ya registra el comando."""


def seed_whatsapp(db: Session, contact: Contact, settings: Settings, *, reset: bool) -> None:
    db.flush()
    context = TenantContext(contact.tenant_id)
    actor = db.scalar(
        select(User).where(
            User.tenant_id == context.tenant_id,
            User.email == "admin@example.com",
            User.role == "admin",
        )
    )
    if actor is None:
        raise ValueError("Falta el administrador de ejemplo")
    consent = current_consent(db, context, contact.id)
    if consent is None or (reset and consent.decision != "opt_in"):
        db.add(
            ConsentRecord(
                tenant_id=context.tenant_id,
                contact_id=contact.id,
                decision="opt_in",
                source="admin_import",
                occurred_at=datetime.now(UTC),
                recorded_by=actor.id,
            )
        )
        db.flush()
    elif consent.decision != "opt_in":
        return
    if reset:
        contact.status = "active"
    if reset or current_credential(db, context, contact.id) is None:
        now = datetime.now(UTC)
        db.execute(
            update(WhatsAppCredential)
            .where(
                WhatsAppCredential.tenant_id == context.tenant_id,
                WhatsAppCredential.contact_id == contact.id,
                WhatsAppCredential.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        password = generate_password()
        # La misma maquinaria Fernet, con la configuracion explicita de seed-dev.
        encrypted = (
            Fernet(settings.PASSWORD_ENCRYPTION_KEY.encode("ascii"))
            .encrypt(password.encode("utf-8"))
            .decode("ascii")
        )
        db.add(
            WhatsAppCredential(
                tenant_id=context.tenant_id,
                contact_id=contact.id,
                username="contacto.ejemplo",
                password_hash=hash_password(password),
                password_encrypted=encrypted,
                created_by=actor.id,
                created_at=now,
                expires_at=now + timedelta(days=settings.WHATSAPP_KEY_VALID_DAYS),
            )
        )
        del password
    now = datetime.now(UTC)
    active = db.scalar(
        select(WhatsAppSession.id).where(
            WhatsAppSession.tenant_id == context.tenant_id,
            WhatsAppSession.contact_id == contact.id,
            WhatsAppSession.revoked_at.is_(None),
            WhatsAppSession.expires_at > now,
        )
    )
    if reset or active is None:
        db.execute(
            update(WhatsAppSession)
            .where(
                WhatsAppSession.tenant_id == context.tenant_id,
                WhatsAppSession.revoked_at.is_(None),
                or_(
                    WhatsAppSession.contact_id == contact.id,
                    WhatsAppSession.phone_e164 == contact.phone_e164,
                ),
            )
            .values(revoked_at=now)
        )
        db.add(
            WhatsAppSession(
                tenant_id=context.tenant_id,
                contact_id=contact.id,
                phone_e164=contact.phone_e164,
                started_at=now,
                expires_at=now + timedelta(hours=settings.WHATSAPP_SESSION_HOURS),
            )
        )
