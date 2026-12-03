"""Issue and consume short-lived challenges for an existing WhatsApp conversation."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from time import monotonic, sleep
from urllib.parse import urlencode

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from lockus.core.config import Settings
from lockus.db.models.core import AuditLog
from lockus.db.models.whatsapp_access import WhatsAppAccessState
from lockus.db.models.wialon_access import WialonAccessLink
from lockus.db.session import session_scope


def _digest(nonce: str) -> str:
    return hashlib.sha256(nonce.encode()).hexdigest()


def issue_link(
    db: Session, state: WhatsAppAccessState, now: datetime, *, option_key: str = "flotilla"
) -> str:
    nonce = secrets.token_urlsafe(32)
    link = WialonAccessLink(
        tenant_id=state.tenant_id,
        access_state_id=state.id,
        created_at=now,
        nonce_hash=_digest(nonce),
        selected_option=option_key,
        expires_at=now + timedelta(minutes=10),
    )
    db.add(link)
    db.flush()
    _audit(db, link, "issued")
    return nonce


def valid_link(db: Session, nonce: str, now: datetime) -> bool:
    return (
        db.scalar(
            select(WialonAccessLink.id).where(
                WialonAccessLink.nonce_hash == _digest(nonce),
                WialonAccessLink.used_at.is_(None),
                WialonAccessLink.expires_at > now,
            )
        )
        is not None
    )


def consume_link(db: Session, nonce: str, now: datetime) -> WialonAccessLink | None:
    # The challenge resolves the tenant. No tenant identifier comes from the browser.
    link = db.scalar(
        update(WialonAccessLink)
        .where(
            WialonAccessLink.nonce_hash == _digest(nonce),
            WialonAccessLink.used_at.is_(None),
            WialonAccessLink.expires_at > now,
        )
        .values(used_at=now)
        .returning(WialonAccessLink)
    )
    if link is not None:
        _audit(db, link, "used")
    else:
        known = db.scalar(
            select(WialonAccessLink).where(
                WialonAccessLink.nonce_hash == _digest(nonce), WialonAccessLink.used_at.is_(None)
            )
        )
        if known is not None:
            _audit(db, known, "rejected")
    return link


def replay_result(nonce: str) -> bool | None:
    """Read a recent outcome, allowing an in-flight exchange to finish."""
    deadline = monotonic() + 30
    digest = _digest(nonce)
    while True:
        with session_scope() as db:
            row = db.execute(
                select(WialonAccessLink.result).where(
                    WialonAccessLink.nonce_hash == digest,
                    WialonAccessLink.used_at > datetime.now(UTC) - timedelta(minutes=10),
                )
            ).one_or_none()
        if row is None:
            return False
        if row.result is not None:
            return bool(row.result == "exito")
        if monotonic() >= deadline:
            return None
        sleep(0.1)


def _audit(db: Session, link: WialonAccessLink, action: str) -> None:
    db.add(
        AuditLog(
            tenant_id=link.tenant_id,
            action=f"wialon_access.{action}",
            entity_type="wialon_access_link",
            entity_id=str(link.id),
            detail={"reason": "enlace_invalido"} if action == "rejected" else {},
        )
    )


def public_link(settings: Settings, nonce: str) -> str:
    return f"{settings.WIALON_INGRESS_PUBLIC_URL.rstrip('/')}/acceso/wialon/{nonce}"


def login_url(settings: Settings, nonce: str) -> str:
    callback = f"{public_link(settings, nonce)}/retorno"
    query = urlencode(
        {
            "client_id": settings.WIALON_LOGIN_CLIENT_ID,
            "access_type": "0x100",
            "activation_time": "0",
            "duration": "600",
            "flags": "0x1",
            "lang": "es",
            "response_type": "hash",
            "redirect_uri": callback,
        }
    )
    return f"{settings.WIALON_LOGIN_URL}?{query}"
