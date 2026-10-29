"""Historico de consentimiento: inserciones, sin actualizacion ni borrado."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.models.customers import ConsentRecord, Contact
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
