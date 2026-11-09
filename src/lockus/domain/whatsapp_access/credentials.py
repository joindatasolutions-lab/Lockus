"""Generacion, revelacion auditada y revocacion bajo contexto de organizacion."""

import re
import secrets
import string
import unicodedata
from datetime import UTC, datetime, timedelta
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.core.problems import Problem
from lockus.db.models.core import User
from lockus.db.models.customers import ConsentRecord, Contact
from lockus.db.models.whatsapp_access import WhatsAppCredential
from lockus.domain.clients.common import find
from lockus.domain.whatsapp_access.schemas import CredentialView, PasswordView
from lockus.security.audit import audit
from lockus.security.password_vault import decrypt_password, encrypt_password
from lockus.security.passwords import hash_password
from lockus.security.rbac import TenantContext

PASSWORD_ALPHABET = "".join(c for c in string.ascii_letters + string.digits if c not in "0O1lI")


def suggest_username(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    suggestion = re.sub(r"[^a-z0-9._-]+", ".", ascii_name.lower()).strip("._-")[:30]
    return suggestion if len(suggestion) >= 3 else "contacto"


def generate_password() -> str:
    return "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(10))


def has_consent(
    db: Session, context: TenantContext, contact_id: UUID, *, now: datetime | None = None
) -> bool:
    decision = db.scalar(
        select(ConsentRecord.decision)
        .where(
            ConsentRecord.tenant_id == context.tenant_id,
            ConsentRecord.contact_id == contact_id,
            ConsentRecord.occurred_at <= (now or datetime.now(UTC)),
        )
        .order_by(ConsentRecord.occurred_at.desc(), ConsentRecord.id.desc())
        .limit(1)
    )
    return decision == "opt_in"


def current_credential(
    db: Session, context: TenantContext, contact_id: UUID, *, now: datetime | None = None
) -> WhatsAppCredential | None:
    return db.scalar(
        select(WhatsAppCredential).where(
            WhatsAppCredential.tenant_id == context.tenant_id,
            WhatsAppCredential.contact_id == contact_id,
            WhatsAppCredential.revoked_at.is_(None),
            WhatsAppCredential.expires_at > (now or datetime.now(UTC)),
        )
    )


def generate(
    db: Session, context: TenantContext, actor: User, contact_id: UUID, username: str
) -> CredentialView:
    if re.fullmatch(r"[a-z0-9._-]{3,30}", username) is None:
        raise Problem(422, "validation_error")
    find(db, context, Contact, contact_id, for_update=True)
    if not has_consent(db, context, contact_id):
        raise Problem(409, "consent_required")
    now = datetime.now(UTC)
    try:
        # La revocacion y el alta son atomicas incluso ante una colision concurrente de usuario.
        with db.begin_nested():
            old = db.scalar(
                select(WhatsAppCredential)
                .where(
                    WhatsAppCredential.tenant_id == context.tenant_id,
                    WhatsAppCredential.contact_id == contact_id,
                    WhatsAppCredential.revoked_at.is_(None),
                )
                .with_for_update()
            )
            if old:
                old.revoked_at = now
                db.flush()
            password = generate_password()
            row = WhatsAppCredential(
                tenant_id=context.tenant_id,
                contact_id=contact_id,
                username=username,
                password_hash=hash_password(password),
                password_encrypted=encrypt_password(password),
                created_by=actor.id,
                created_at=now,
                expires_at=now + timedelta(days=get_settings().WHATSAPP_KEY_VALID_DAYS),
            )
            db.add(row)
            db.flush()
    except IntegrityError as error:
        diagnostic = getattr(error.orig, "diag", None)
        if getattr(diagnostic, "constraint_name", None) == "un_credenciales_whatsapp_usuario":
            raise Problem(409, "usuario_en_uso") from None
        raise
    audit(
        db,
        actor,
        "acceso_whatsapp.clave_generada",
        tenant_id=context.tenant_id,
        entity_id=str(contact_id),
    )
    return CredentialView(username=row.username, expires_at=row.expires_at)


def reveal(db: Session, context: TenantContext, actor: User, contact_id: UUID) -> PasswordView:
    find(db, context, Contact, contact_id, for_update=True)
    row = current_credential(db, context, contact_id)
    if row is None:
        raise Problem(404, "password_not_available")
    password = decrypt_password(row.password_encrypted)
    access_text = f"ACCESO {row.username} {password}"
    public_number = get_settings().WHATSAPP_PUBLIC_NUMBER
    url = f"https://wa.me/{public_number.lstrip('+')}?text={quote(access_text, safe='')}"
    audit(
        db,
        actor,
        "acceso_whatsapp.clave_vista",
        tenant_id=context.tenant_id,
        entity_id=str(contact_id),
    )
    # La auditoria de lectura se persiste antes de devolver el secreto.
    db.commit()
    return PasswordView(
        username=row.username,
        password=password,
        expires_at=row.expires_at,
        access_text=access_text,
        whatsapp_url=url if public_number else None,
    )


def revoke(db: Session, context: TenantContext, actor: User, contact_id: UUID) -> None:
    find(db, context, Contact, contact_id, for_update=True)
    rows = db.scalars(
        select(WhatsAppCredential)
        .where(
            WhatsAppCredential.tenant_id == context.tenant_id,
            WhatsAppCredential.contact_id == contact_id,
            WhatsAppCredential.revoked_at.is_(None),
        )
        .with_for_update()
    )
    for row in rows:
        row.revoked_at = datetime.now(UTC)
    audit(
        db,
        actor,
        "acceso_whatsapp.clave_revocada",
        tenant_id=context.tenant_id,
        entity_id=str(contact_id),
    )
    db.flush()
