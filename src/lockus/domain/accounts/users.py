"""Altas, cambios y acceso a credenciales bajo alcance de tenant."""

import secrets
from uuid import UUID

from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.core import User
from lockus.domain.accounts.pagination import decode_cursor
from lockus.domain.accounts.schemas import UserCreate, UserPatch
from lockus.security.audit import audit, deny
from lockus.security.password_vault import decrypt_password, encrypt_password
from lockus.security.passwords import hash_password
from lockus.security.rbac import TenantContext
from lockus.security.sessions import revoke_sessions


def set_password(user: User, password: str) -> None:
    user.password_hash = hash_password(password)
    user.password_encrypted = encrypt_password(password)


def find_user(db: Session, context: TenantContext, user_id: UUID) -> User:
    user = db.scalar(select(User).where(User.id == user_id, User.tenant_id == context.tenant_id))
    if user is None:
        raise Problem(404, "not_found")
    return user


def list_users(db: Session, context: TenantContext, cursor: str | None, limit: int) -> list[User]:
    query = select(User).where(User.tenant_id == context.tenant_id)
    if cursor:
        query = query.where(tuple_(User.created_at, User.id) > decode_cursor(cursor))
    return list(db.scalars(query.order_by(User.created_at, User.id).limit(limit)))


def create_user(
    db: Session,
    actor: User | None,
    tenant_id: UUID | None,
    data: UserCreate,
    *,
    super_admin: bool = False,
) -> tuple[User, str]:
    if db.scalar(select(User.id).where(func.lower(User.email) == data.email.lower())):
        raise Problem(409, "conflict")
    password = data.password or secrets.token_urlsafe(12)
    user = User(
        tenant_id=tenant_id,
        email=data.email.lower(),
        display_name=data.display_name,
        role="super_admin" if super_admin else data.role,
        is_active=True,
        can_use_test_mode=data.can_use_test_mode,
        must_change_password=True,
    )
    set_password(user, password)
    db.add(user)
    db.flush()
    if actor:
        audit(db, actor, "user.created", entity_id=str(user.id), tenant_id=tenant_id)
    return user, password


def patch_user(db: Session, actor: User, target: User, data: UserPatch) -> User:
    for key, value in data.model_dump(exclude_unset=True).items():
        if value is None:
            raise Problem(422, "validation_error")
        setattr(target, key, value)
    if not target.is_active:
        revoke_sessions(db, target)
    audit(db, actor, "user.updated", entity_id=str(target.id), tenant_id=target.tenant_id)
    db.flush()
    return target


def reset_password(db: Session, actor: User, target: User, supplied: str | None) -> str:
    password = supplied or secrets.token_urlsafe(12)
    set_password(target, password)
    target.must_change_password = True
    revoke_sessions(db, target)
    audit(db, actor, "user.password_reset", entity_id=str(target.id), tenant_id=target.tenant_id)
    return password


def reveal_password(db: Session, actor: User, target: User) -> str:
    if actor.role != "super_admin" and (
        actor.role != "admin"
        or target.tenant_id != actor.tenant_id
        or target.role not in {"operator", "viewer"}
    ):
        deny(db, actor)
    if target.password_encrypted is None:
        raise Problem(404, "password_not_available")
    password = decrypt_password(target.password_encrypted)
    audit(db, actor, "user.password_revealed", entity_id=str(target.id), tenant_id=target.tenant_id)
    db.commit()
    return password
