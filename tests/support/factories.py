"""Datos sinteticos compartidos para las pruebas de dominios."""

import uuid

from sqlalchemy.orm import Session

from lockus.db.models.core import Tenant, User
from lockus.domain.accounts.users import set_password

TEST_PASSWORD = "abcde"


def make_tenant(db: Session, **overrides: object) -> Tenant:
    values = {"slug": f"test-{uuid.uuid7().hex[:24]}", "name": "Synthetic tenant", **overrides}
    tenant = Tenant(**values)
    db.add(tenant)
    db.commit()
    return tenant


def make_user(
    db: Session,
    tenant: Tenant | None = None,
    *,
    role: str = "viewer",
    password: str = TEST_PASSWORD,
    **overrides: object,
) -> User:
    if tenant is None and role != "super_admin":
        tenant = make_tenant(db)
    user = User(
        **{
            "tenant_id": tenant.id if tenant else None,
            "role": role,
            "email": f"synthetic-{uuid.uuid7().hex}@example.invalid",
            "display_name": "Synthetic user",
            "is_active": True,
            "must_change_password": False,
            "can_use_test_mode": False,
            **overrides,
        }
    )
    set_password(user, password)
    db.add(user)
    db.commit()
    return user
