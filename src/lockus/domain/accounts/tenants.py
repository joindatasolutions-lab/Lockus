"""Gestion de tenants y primer administrador."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, tuple_, update
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.core import Session as LoginSession
from lockus.db.models.core import Tenant, User
from lockus.domain.accounts.pagination import decode_cursor
from lockus.domain.accounts.schemas import TenantCreate, TenantPatch, UserCreate
from lockus.domain.accounts.users import create_user
from lockus.security.audit import audit, deny


def get_tenant(db: Session, tenant_id: UUID) -> Tenant:
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise Problem(404, "not_found")
    return tenant


def list_tenants(db: Session, cursor: str | None, limit: int) -> list[Tenant]:
    query = select(Tenant)
    if cursor:
        query = query.where(tuple_(Tenant.created_at, Tenant.id) > decode_cursor(cursor))
    return list(db.scalars(query.order_by(Tenant.created_at, Tenant.id).limit(limit)))


def create_tenant(db: Session, actor: User, data: TenantCreate) -> Tenant:
    tenant = Tenant(**data.model_dump())
    db.add(tenant)
    db.flush()
    audit(db, actor, "tenant.created", tenant_id=tenant.id, entity_id=str(tenant.id))
    return tenant


def patch_tenant(db: Session, actor: User, tenant_id: UUID, data: TenantPatch) -> Tenant:
    tenant = get_tenant(db, tenant_id)
    for key, value in data.model_dump(exclude_unset=True).items():
        if key in {"name", "status"} and value is None:
            raise Problem(422, "validation_error")
        setattr(tenant, key, value)
    if tenant.status == "suspended":
        db.execute(
            update(LoginSession)
            .where(LoginSession.tenant_id == tenant.id)
            .values(revoked_at=datetime.now(UTC))
        )
    audit(db, actor, "tenant.updated", tenant_id=tenant.id, entity_id=str(tenant.id))
    db.flush()
    return tenant


def first_admin(db: Session, actor: User, tenant_id: UUID, data: UserCreate) -> tuple[User, str]:
    get_tenant(db, tenant_id)
    if db.scalar(select(User.id).where(User.tenant_id == tenant_id, User.role == "admin")):
        raise Problem(409, "conflict")
    return create_user(db, actor, tenant_id, data.model_copy(update={"role": "admin"}))


def set_test_mode(db: Session, actor: User, tenant_id: UUID, enabled: bool) -> Tenant:
    if actor.role != "super_admin" and (actor.role != "admin" or not actor.can_use_test_mode):
        deny(db, actor)
    tenant = get_tenant(db, tenant_id)
    tenant.test_mode = enabled
    audit(db, actor, "tenant.test_mode_changed", tenant_id=tenant.id)
    return tenant


def tenant_view(tenant: Tenant) -> dict[str, object]:
    return {
        key: getattr(tenant, key)
        for key in (
            "id",
            "slug",
            "name",
            "status",
            "test_mode",
            "default_timezone",
            "meta_waba_id",
            "meta_phone_number_id",
        )
    }
