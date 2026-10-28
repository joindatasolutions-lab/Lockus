"""Limites de intentos persistidos por email e IP."""

import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.core.problems import Problem
from lockus.db.models.core import LoginAttempt


def check_throttle(db: Session, email: str, ip: str | None) -> None:
    settings = get_settings()
    now = datetime.now(UTC)
    cutoff = now - timedelta(seconds=settings.LOGIN_WINDOW_SECONDS)
    for condition, maximum in [
        (LoginAttempt.email_lower == email, settings.LOGIN_MAX_FAILURES),
        (LoginAttempt.ip == ip, 20),
    ]:
        count, oldest = db.execute(
            select(func.count(), func.min(LoginAttempt.attempted_at)).where(
                condition, LoginAttempt.succeeded.is_(False), LoginAttempt.attempted_at > cutoff
            )
        ).one()
        if count >= maximum and oldest is not None:
            wait = max(1, math.ceil((oldest - cutoff).total_seconds()))
            raise Problem(429, "too_many_attempts", {"Retry-After": str(wait)})
