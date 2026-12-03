"""Historico de consentimiento: inserciones, sin actualizacion ni borrado."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from lockus.db.models.customers import ConsentRecord, Contact
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.domain.clients.common import find, paginate
from lockus.domain.clients.schemas import ConsentCreate
from lockus.security.rbac import TenantContext


def history(
    db: Session,
    context: TenantContext,
    contact_id: UUID,
    cursor: str | None,
    limit: int,
) -> tuple[list[ConsentRecord], str | None]:
    find(db, context, Contact, contact_id)
    return paginate(
        db,
        context,
        ConsentRecord,
        select(ConsentRecord).where(ConsentRecord.contact_id == contact_id),
        cursor,
        limit,
    )


def record(
    db: Session,
    context: TenantContext,
    contact_id: UUID,
    actor_id: UUID,
    data: ConsentCreate,
) -> ConsentRecord:
    find(db, context, Contact, contact_id)
    row = ConsentRecord(
        tenant_id=context.tenant_id,
        contact_id=contact_id,
        recorded_by=actor_id,
        **data.model_dump(),
    )
    db.add(row)
    db.flush()
    return row


def chat_decision(
    db: Session,
    tenant_id: UUID,
    contact_id: UUID,
    phone: str,
    now: datetime,
) -> str | None:
    """A Wialon opt-in applies only to the phone recorded at that login."""
    same_number = (
        select(WhatsAppSession.id)
        .where(
            WhatsAppSession.tenant_id == tenant_id,
            WhatsAppSession.contact_id == contact_id,
            WhatsAppSession.method == "wialon",
            WhatsAppSession.phone_e164 == phone,
            WhatsAppSession.started_at == ConsentRecord.occurred_at,
        )
        .exists()
    )
    return db.scalar(
        select(ConsentRecord.decision)
        .where(
            ConsentRecord.tenant_id == tenant_id,
            ConsentRecord.contact_id == contact_id,
            ConsentRecord.occurred_at <= now,
            or_(ConsentRecord.source != "wialon_login", same_number),
        )
        .order_by(ConsentRecord.occurred_at.desc(), ConsentRecord.id.desc())
        .limit(1)
    )
