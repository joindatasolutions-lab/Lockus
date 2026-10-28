"""Grants temporales auditados; revocacion por propietario o admin del tenant."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.core import BreakGlassGrant, User
from lockus.domain.accounts.pagination import decode_cursor
from lockus.domain.accounts.schemas import GrantCreate
from lockus.domain.accounts.tenants import get_tenant
from lockus.security.audit import audit


def create_grant(db: Session, actor: User, data: GrantCreate) -> BreakGlassGrant:
    get_tenant(db, data.tenant_id)
    now = datetime.now(UTC)
    grant = BreakGlassGrant(
        tenant_id=data.tenant_id,
        granted_to_user_id=actor.id,
        reason=data.reason,
        created_at=now,
        expires_at=now + timedelta(minutes=data.minutes),
    )
    db.add(grant)
    db.flush()
    audit(db, actor, "break_glass.created", entity_id=str(grant.id), tenant_id=data.tenant_id)
    return grant


def list_grants(db: Session, actor: User, cursor: str | None, limit: int) -> list[BreakGlassGrant]:
    query = select(BreakGlassGrant)
    if actor.role != "super_admin":
        query = query.where(BreakGlassGrant.tenant_id == actor.tenant_id)
    if cursor:
        query = query.where(
            tuple_(BreakGlassGrant.created_at, BreakGlassGrant.id) > decode_cursor(cursor)
        )
    return list(
        db.scalars(query.order_by(BreakGlassGrant.created_at, BreakGlassGrant.id).limit(limit))
    )


def revoke_grant(db: Session, actor: User, grant_id: UUID) -> None:
    query = select(BreakGlassGrant).where(BreakGlassGrant.id == grant_id)
    if actor.role == "admin":
        query = query.where(BreakGlassGrant.tenant_id == actor.tenant_id)
    else:
        query = query.where(BreakGlassGrant.granted_to_user_id == actor.id)
    grant = db.scalar(query)
    if grant is None:
        raise Problem(404, "not_found")
    grant.revoked_at = datetime.now(UTC)
    audit(db, actor, "break_glass.revoked", entity_id=str(grant.id), tenant_id=grant.tenant_id)


def grant_view(grant: BreakGlassGrant) -> dict[str, object]:
    return {
        key: getattr(grant, key)
        for key in (
            "id",
            "tenant_id",
            "granted_to_user_id",
            "reason",
            "created_at",
            "expires_at",
            "revoked_at",
        )
    }
