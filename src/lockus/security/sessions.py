"""Sesiones revocables, con vencimiento absoluto e inactividad."""

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.core.problems import Problem
from lockus.db.models.core import Session as LoginSession
from lockus.db.models.core import Tenant, User
from lockus.db.session import get_session
from lockus.security.csrf import check_csrf, token_hash

Database = Annotated[Session, Depends(get_session)]


@dataclass
class Principal:
    user: User
    session: LoginSession


def create_session(db: Session, user: User, ip: str | None, agent: str | None) -> tuple[str, str]:
    settings = get_settings()
    now = datetime.now(UTC)
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            user_id=user.id,
            tenant_id=user.tenant_id,
            token_hash=token_hash(token),
            csrf_hash=token_hash(csrf),
            last_seen_at=now,
            idle_expires_at=now + timedelta(minutes=settings.SESSION_IDLE_MINUTES),
            absolute_expires_at=now + timedelta(hours=settings.SESSION_ABSOLUTE_HOURS),
            ip=ip,
            user_agent=agent,
        )
    )
    return token, csrf


def revoke_sessions(db: Session, user: User) -> None:
    db.execute(
        update(LoginSession)
        .where(LoginSession.user_id == user.id, LoginSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def current_session(request: Request, db: Database) -> Principal:
    token = request.cookies.get("lockus_session", "")
    session = db.scalar(select(LoginSession).where(LoginSession.token_hash == token_hash(token)))
    now = datetime.now(UTC)
    if (
        session is None
        or session.revoked_at
        or min(session.idle_expires_at, session.absolute_expires_at) <= now
    ):
        raise Problem(401, "unauthorized")
    user = db.get(User, session.user_id)
    if user is None or not user.is_active or user.tenant_id != session.tenant_id:
        raise Problem(401, "unauthorized")
    if user.tenant_id:
        tenant = db.get(Tenant, user.tenant_id)
        if tenant is None or tenant.status != "active":
            raise Problem(401, "unauthorized")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        check_csrf(request, session.csrf_hash)
    if user.must_change_password and request.url.path not in {
        "/api/v1/auth/me",
        "/api/v1/auth/logout",
        "/api/v1/auth/change-password",
    }:
        raise Problem(403, "password_change_required")
    session.last_seen_at = now
    session.idle_expires_at = min(
        now + timedelta(minutes=get_settings().SESSION_IDLE_MINUTES), session.absolute_expires_at
    )
    return Principal(user, session)


Authenticated = Annotated[Principal, Depends(current_session)]
