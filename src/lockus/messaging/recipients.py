"""Read rule recipients using tenant-scoped contact pagination."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.models.customers import Contact
from lockus.db.models.events import RuleRecipient
from lockus.domain.clients.common import paginate
from lockus.messaging import crud
from lockus.security.rbac import TenantContext


def list_recipients(
    db: Session, context: TenantContext, identifier: UUID, cursor: str | None, limit: int
) -> tuple[list[Contact], str | None]:
    crud.rule(db, context.tenant_id, identifier)
    query = (
        select(Contact)
        .join(
            RuleRecipient,
            (RuleRecipient.tenant_id == Contact.tenant_id)
            & (RuleRecipient.contact_id == Contact.id),
        )
        .where(RuleRecipient.rule_id == identifier)
    )
    return paginate(db, context, Contact, query, cursor, limit)
