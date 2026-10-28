"""Auditoria sin cuerpos, credenciales ni contenido sensible."""

from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from lockus.core.context import request_id
from lockus.core.problems import Problem
from lockus.db.models.core import AuditLog, User


def audit(
    db: Session,
    actor: User,
    action: str,
    *,
    entity_id: str | None = None,
    tenant_id: UUID | None = None,
    request: Request | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_user_id=actor.id,
            actor_role=actor.role,
            action=action,
            tenant_id=tenant_id if isinstance(tenant_id, UUID) else actor.tenant_id,
            entity_type="user" if action.startswith("user.") else None,
            entity_id=entity_id,
            request_id=getattr(request.state, "request_id", None)
            if request
            else request_id.get() or None,
        )
    )


def deny(db: Session, actor: User, request: Request | None = None) -> None:
    audit(db, actor, "authz.denied", request=request)
    db.commit()
    raise Problem(403, "forbidden")
