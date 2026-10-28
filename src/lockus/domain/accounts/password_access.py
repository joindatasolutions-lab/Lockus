"""Busqueda de objetivos de revelacion sin exponer ids de otros tenants."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.core import User


def password_target(db: Session, actor: User, user_id: UUID) -> User:
    query = select(User).where(User.id == user_id)
    if actor.role != "super_admin":
        query = query.where(User.tenant_id == actor.tenant_id)
    target = db.scalar(query)
    if target is None:
        raise Problem(404, "not_found")
    return target
