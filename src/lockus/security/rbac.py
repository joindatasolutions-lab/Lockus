"""RBAC y contexto tenant exclusivamente de la sesion o del grant."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from fastapi import Request
from sqlalchemy import select

from lockus.core.problems import Problem
from lockus.db.models.core import BreakGlassGrant, Tenant
from lockus.security.audit import audit, deny
from lockus.security.sessions import Authenticated, Database, Principal


@dataclass(frozen=True)
class TenantContext:
    tenant_id: UUID


def require_role(*roles: str) -> Callable[..., Principal]:
    def dependency(request: Request, db: Database, principal: Authenticated) -> Principal:
        if principal.user.role not in roles:
            deny(db, principal.user, request)
        return principal

    return dependency


def resolve_tenant(
    db: Database, principal: Principal, target: UUID, request: Request
) -> TenantContext:
    user = principal.user
    if user.role != "super_admin":
        if target != user.tenant_id:
            raise Problem(404, "not_found")
        return TenantContext(target)
    grant = db.scalar(
        select(BreakGlassGrant).where(
            BreakGlassGrant.tenant_id == target,
            BreakGlassGrant.granted_to_user_id == user.id,
            BreakGlassGrant.revoked_at.is_(None),
            BreakGlassGrant.expires_at > datetime.now(UTC),
        )
    )
    if grant is None:
        raise Problem(403, "break_glass_required")
    tenant = db.get(Tenant, target)
    if tenant is None or tenant.status != "active":
        raise Problem(403, "tenant_suspended")
    audit(
        db, user, "break_glass.access", tenant_id=target, entity_id=str(grant.id), request=request
    )
    # Guardar el acceso incluso si la operacion posterior termina denegada.
    db.commit()
    return TenantContext(target)


def tenant_context(request: Request, db: Database, principal: Authenticated) -> TenantContext:
    if principal.user.tenant_id is not None:
        return TenantContext(principal.user.tenant_id)
    try:
        target = UUID(request.headers.get("X-Tenant-Id", ""))
    except ValueError:
        raise Problem(403, "break_glass_required") from None
    return resolve_tenant(db, principal, target, request)
