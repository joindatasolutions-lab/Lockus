"""Synthetic access flow builders; no external service or real secret."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from cryptography.fernet import Fernet
from sqlalchemy import select

from lockus.db.models.events import OutboundMessage
from lockus.db.models.whatsapp_access import WhatsAppAccessState, WhatsAppCredential
from lockus.messaging.access import TEXTS, route_access
from lockus.messaging.access_menu import GREETING, after_login_text, options_text
from lockus.security import password_vault
from lockus.security.passwords import hash_password

PASSWORD = "SyntheticSecret89"
USERNAME = "ana.synthetic"


def menu_body(key: str = "menu") -> str:
    """Expected fixed reply showing the greeting and the numbered menu."""
    return TEXTS[key].format(greeting=GREETING, options=options_text()).strip()


def success_body(world, option_key: str | None = None) -> str:
    return (
        TEXTS["success"]
        .format(name=world.contact.full_name, hours=24, after_login=after_login_text(option_key))
        .strip()
    )


def make_credential(db, world, monkeypatch, *, username=USERNAME, now=None):
    at = now or datetime.now(UTC)
    settings = SimpleNamespace(PASSWORD_ENCRYPTION_KEY=Fernet.generate_key().decode())
    monkeypatch.setattr(password_vault, "get_settings", lambda: settings)
    row = WhatsAppCredential(
        tenant_id=world.tenant.id,
        contact_id=world.contact.id,
        username=username,
        password_hash=hash_password(PASSWORD),
        password_encrypted=password_vault.encrypt_password(PASSWORD),
        created_by=world.actor.id,
        expires_at=at + timedelta(days=30),
    )
    db.add(row)
    db.flush()
    return row


def send(db, world, phone, body, *, now, wamid=None):
    result = route_access(
        db, world.tenant.id, phone, wamid or str(uuid.uuid7()), body, now, now=now
    )
    db.flush()
    return result


def get_state(db, world, phone):
    return db.scalar(
        select(WhatsAppAccessState).where(
            WhatsAppAccessState.tenant_id == world.tenant.id,
            WhatsAppAccessState.phone_e164 == phone,
        )
    )


def replies(db, world, phone):
    return list(
        db.scalars(
            select(OutboundMessage)
            .where(
                OutboundMessage.tenant_id == world.tenant.id,
                OutboundMessage.destination_phone_e164 == phone,
                OutboundMessage.authentication.is_(True),
            )
            .order_by(OutboundMessage.created_at, OutboundMessage.id)
        )
    )
