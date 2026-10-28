"""Login y cambio de contrasena; el vault nunca autentica."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.core import LoginAttempt, Tenant, User
from lockus.domain.accounts.users import set_password
from lockus.security.audit import audit
from lockus.security.passwords import hasher, verify_password
from lockus.security.sessions import create_session, revoke_sessions
from lockus.security.throttle import check_throttle


def login(
    db: Session, email: str, password: str, ip: str | None, agent: str | None
) -> tuple[User, str, str]:
    email = email.strip().lower()
    check_throttle(db, email, ip)
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    verified = verify_password(user.password_hash if user else None, password)
    tenant = db.get(Tenant, user.tenant_id) if user and user.tenant_id else None
    allowed = (
        verified
        and user is not None
        and user.is_active
        and (user.tenant_id is None or (tenant is not None and tenant.status == "active"))
    )
    db.add(LoginAttempt(email_lower=email, ip=ip, succeeded=bool(allowed)))
    if not allowed or user is None:
        db.commit()
        raise Problem(401, "invalid_credentials")
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hasher.hash(password)
    user.last_login_at = datetime.now(UTC)
    token, csrf = create_session(db, user, ip, agent)
    audit(db, user, "auth.login")
    return user, token, csrf


def change_password(db: Session, user: User, current: str, new: str) -> None:
    if not verify_password(user.password_hash, current):
        raise Problem(401, "invalid_credentials")
    set_password(user, new)
    user.must_change_password = False
    revoke_sessions(db, user)
    audit(db, user, "user.password_changed", entity_id=str(user.id))
