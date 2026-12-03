"""Session resolution and replacement, serialized by the contact row."""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.db.models.customers import Contact
from lockus.db.models.whatsapp_access import WhatsAppSession


def active_session(
    db: Session, tenant_id: UUID, phone: str, now: datetime
) -> WhatsAppSession | None:
    return db.scalar(
        select(WhatsAppSession).where(
            WhatsAppSession.tenant_id == tenant_id,
            WhatsAppSession.phone_e164 == phone,
            WhatsAppSession.revoked_at.is_(None),
            WhatsAppSession.expires_at > now,
        )
    )


def start_session(
    db: Session,
    contact: Contact,
    phone: str,
    now: datetime,
    *,
    wialon_user_id: UUID | None = None,
    customer_id: UUID | None = None,
    visible_wialon_units: list[str] | None = None,
) -> WhatsAppSession:
    # Different sender states may authenticate the same contact concurrently.
    db.scalar(
        select(Contact.id)
        .where(Contact.tenant_id == contact.tenant_id, Contact.id == contact.id)
        .with_for_update()
    )
    db.execute(
        update(WhatsAppSession)
        .where(
            WhatsAppSession.tenant_id == contact.tenant_id,
            WhatsAppSession.revoked_at.is_(None),
            or_(
                WhatsAppSession.contact_id == contact.id,
                WhatsAppSession.phone_e164 == phone,
            ),
        )
        .values(revoked_at=now)
    )
    row = WhatsAppSession(
        tenant_id=contact.tenant_id,
        contact_id=contact.id,
        phone_e164=phone,
        method="wialon" if wialon_user_id is not None else "lockus",
        wialon_user_id=wialon_user_id,
        customer_id=customer_id,
        visible_wialon_units=visible_wialon_units,
        started_at=now,
        expires_at=now + timedelta(hours=get_settings().WHATSAPP_SESSION_HOURS),
        last_message_at=now,
    )
    db.add(row)
    db.flush()
    return row
