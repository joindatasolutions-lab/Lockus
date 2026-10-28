"""Alta idempotente del primer superusuario."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.core import User
from lockus.domain.accounts.schemas import UserCreate
from lockus.domain.accounts.users import create_user
from lockus.security.passwords import validate_password


def bootstrap(db: Session, email: str, password: str) -> None:
    validate_password(password)
    data = UserCreate(email=email, display_name="Super admin", password=password)
    existing = db.scalar(select(User).where(func.lower(User.email) == data.email.lower()))
    if existing:
        if existing.role != "super_admin":
            raise Problem(409, "conflict")
        return
    user, _ = create_user(db, None, None, data, super_admin=True)
    user.must_change_password = False
