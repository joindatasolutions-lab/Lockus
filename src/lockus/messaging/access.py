"""Fixed authentication conversation; no access message enters the AI pipeline."""

import re
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.core.logging import mask_phone
from lockus.db.models.core import AuditLog
from lockus.db.models.whatsapp_access import (
    WhatsAppAccessState,
    WhatsAppCredential,
    WhatsAppSession,
)
from lockus.domain.whatsapp_access.verification import verify_credential
from lockus.messaging.access_menu import GREETING, after_login_text, option_for, options_text
from lockus.messaging.access_replies import TEXTS as TEXTS
from lockus.messaging.access_replies import reply as _reply
from lockus.messaging.access_sessions import active_session, start_session
from lockus.messaging.chat_consent import unsubscribe
from lockus.messaging.wialon_access_links import issue_link, public_link
from lockus.security.password_vault import decrypt_password, encrypt_password
from lockus.security.rbac import TenantContext


def _state(
    db: Session, tenant_id: UUID, phone: str, now: datetime
) -> tuple[WhatsAppAccessState, bool]:
    inserted = db.scalar(
        insert(WhatsAppAccessState)
        .values(tenant_id=tenant_id, phone_e164=phone, expires_at=now + timedelta(minutes=10))
        .on_conflict_do_nothing(
            index_elements=[WhatsAppAccessState.tenant_id, WhatsAppAccessState.phone_e164]
        )
        .returning(WhatsAppAccessState.id)
    )
    row = db.scalar(
        select(WhatsAppAccessState)
        .where(WhatsAppAccessState.tenant_id == tenant_id, WhatsAppAccessState.phone_e164 == phone)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    assert row is not None
    return row, inserted is not None


def _reset(state: WhatsAppAccessState, now: datetime, *, menu: bool = False) -> None:
    """Back to the username step (keeping the chosen option), or to the menu when `menu`."""
    state.status = "esperando_opcion" if menu else "esperando_usuario"
    state.candidate_username = None
    if menu:
        state.selected_option = None
    state.expires_at = now + timedelta(minutes=10)


def _show_menu(db: Session, state: WhatsAppAccessState, key: str, now: datetime) -> None:
    _reply(db, state, key, now, greeting=GREETING, options=options_text())


def _verify(
    db: Session, state: WhatsAppAccessState, username: str, password: str, now: datetime
) -> None:
    contact = verify_credential(db, TenantContext(state.tenant_id), username, password, now=now)
    known = db.scalar(
        select(WhatsAppCredential.contact_id)
        .where(
            WhatsAppCredential.tenant_id == state.tenant_id,
            WhatsAppCredential.username == username,
        )
        .order_by(WhatsAppCredential.created_at.desc())
        .limit(1)
    )
    db.add(
        AuditLog(
            tenant_id=state.tenant_id,
            action="acceso_whatsapp.ok" if contact else "acceso_whatsapp.fallo",
            entity_type="contact",
            entity_id=str(contact.id if contact else known) if contact or known else None,
            detail={
                "contact_id": str(contact.id if contact else known) if contact or known else None,
                "phone": mask_phone(state.phone_e164),
            },
        )
    )
    _reset(state, now)
    if contact is not None:
        start_session(db, contact, state.phone_e164, now)
        state.attempts = 0
        # No pending username survives a successful login or later administrative closure.
        state.expires_at = now
        _reply(
            db,
            state,
            "success",
            now,
            name=contact.full_name,
            hours=get_settings().WHATSAPP_SESSION_HOURS,
            after_login=after_login_text(state.selected_option),
        )
        state.selected_option = None
    else:
        state.attempts += 1
        if state.attempts >= get_settings().WHATSAPP_ACCESS_MAX_ATTEMPTS:
            state.locked_until = now + timedelta(minutes=30)
        _reply(db, state, "failure", now)


def route_access(
    db: Session,
    tenant_id: UUID,
    phone: str,
    wamid: str,
    body: str | None,
    received_at: datetime,
    *,
    now: datetime | None = None,
) -> WhatsAppSession | None:
    """Return an authenticated session only for a fresh ordinary inbound message."""
    at = now or datetime.now(UTC)
    if received_at <= at - timedelta(hours=24) or received_at > at + timedelta(minutes=5):
        return None
    state, fresh = _state(db, tenant_id, phone, at)
    if wamid in state.processed_wamids:
        return None
    state.processed_wamids = [*state.processed_wamids, wamid]
    state.last_message_at = max(
        state.last_message_at if not fresh else min(received_at, at), min(received_at, at)
    )
    text = (body or "").strip()
    if text.upper() == "BAJA":
        unsubscribe(db, state, at)
        _reset(state, at, menu=True)
        state.expires_at = at
        _reply(db, state, "unsubscribe", at)
        return None
    if state.locked_until is not None and state.locked_until > at:
        return None
    if state.locked_until is not None or at >= state.window_started_at + timedelta(
        minutes=get_settings().WHATSAPP_ACCESS_WINDOW_MINUTES
    ):
        state.attempts = 0
        state.locked_until = None
        state.window_started_at = at
    shortcut = text.split(maxsplit=1)[0].upper() == "ACCESO" if text else False
    wants_wialon = text.upper() == "ENTRAR" or (shortcut and len(text.split()) < 3)
    auth = active_session(db, tenant_id, phone, at)
    if auth is not None:
        if text.upper() not in {"SALIR", "CANCELAR"} and not shortcut and not wants_wialon:
            auth.last_message_at = min(received_at, at)
            return auth
        if text.upper() == "SALIR":
            auth.revoked_at = at
            _reset(state, at, menu=True)
            _reply(db, state, "closed", at)
            return None
    expired = state.expires_at <= at
    if fresh or expired:
        _reset(state, at, menu=True)
    if text.upper() == "CANCELAR":
        _reset(state, at, menu=True)
        _reply(db, state, "cancelled", at)
    elif wants_wialon or (text == "4" and (fresh or expired or state.status == "esperando_opcion")):
        nonce = issue_link(db, state, at) if get_settings().WIALON_INGRESS_PUBLIC_URL else None
        if nonce is not None:
            _reply(db, state, "wialon_link", at, link=public_link(get_settings(), nonce))
        else:
            _reply(db, state, "wialon_failure", at)
    elif shortcut:
        parts = text.split(maxsplit=2)
        username, password = (parts[1], parts[2]) if len(parts) == 3 else ("", "")
        _verify(db, state, username, password, at)
    elif fresh or expired:
        _show_menu(db, state, "menu", at)
    elif state.status == "esperando_opcion":
        option = option_for(text)
        if option is None:
            _show_menu(db, state, "menu_invalido", at)
        else:
            state.selected_option = option.key
            state.status = "esperando_usuario"
            _reply(db, state, "username", at)
    elif state.status == "esperando_usuario":
        # Never persist arbitrary content (including an accidental password) as a candidate.
        # Encrypt even a syntactically valid username: a person may paste a password here.
        state.candidate_username = (
            encrypt_password(text) if re.fullmatch(r"[a-z0-9._-]{3,30}", text) else None
        )
        state.status = "esperando_contrasena"
        _reply(db, state, "password", at)
    else:
        username = decrypt_password(state.candidate_username) if state.candidate_username else ""
        _verify(db, state, username, body or "", at)
    db.flush()
    return None
