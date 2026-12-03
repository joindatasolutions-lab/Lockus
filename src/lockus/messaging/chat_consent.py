"""Consent withdrawal and sender session revocation."""

from datetime import datetime

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from lockus.db.models.customers import ConsentRecord, Contact
from lockus.db.models.whatsapp_access import WhatsAppAccessState, WhatsAppSession
from lockus.db.models.wialon_access import WialonAccessLink


def unsubscribe(db: Session, state: WhatsAppAccessState, now: datetime) -> None:
    contact_id = db.scalar(
        select(Contact.id)
        .where(Contact.tenant_id == state.tenant_id, Contact.phone_e164 == state.phone_e164)
        .with_for_update()
    )
    any_session = db.scalars(
        select(WhatsAppSession)
        .where(
            WhatsAppSession.tenant_id == state.tenant_id,
            WhatsAppSession.revoked_at.is_(None),
            or_(
                WhatsAppSession.phone_e164 == state.phone_e164,
                WhatsAppSession.contact_id == contact_id,
            ),
        )
        .with_for_update()
    ).all()
    for row in any_session:
        row.revoked_at = now
    if contact_id is not None:
        db.add(
            ConsentRecord(
                tenant_id=state.tenant_id,
                contact_id=contact_id,
                decision="opt_out",
                source="whatsapp_reply",
                occurred_at=now,
            )
        )
    # Change the claim timestamp even for exchanges currently waiting on Wialon.
    db.execute(
        update(WialonAccessLink)
        .where(
            WialonAccessLink.tenant_id == state.tenant_id,
            WialonAccessLink.access_state_id == state.id,
            WialonAccessLink.expires_at > now,
            WialonAccessLink.result.is_(None),
        )
        .values(used_at=now, result="rechazo")
    )
