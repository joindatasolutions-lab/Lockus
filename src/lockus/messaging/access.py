"""Fixed authentication conversation; no access message enters the AI pipeline."""

from datetime import UTC, datetime, timedelta
from unicodedata import combining, normalize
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
from lockus.messaging.access_menu import (
    GREETING,
    MenuOption,
    option_for,
    options_text,
)
from lockus.messaging.access_replies import TEXTS as TEXTS
from lockus.messaging.access_replies import allow_prompt
from lockus.messaging.access_replies import reply as _reply
from lockus.messaging.access_sessions import active_session, start_session
from lockus.messaging.chat_consent import unsubscribe
from lockus.messaging.wialon_access_links import issue_link, public_link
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


_GREETINGS = {"hola", "buenas", "buenos dias", "buenas tardes", "buenas noches", "menu", "inicio"}


def _reset(state: WhatsAppAccessState, now: datetime) -> None:
    state.status = "esperando_opcion"
    state.candidate_username = None
    state.selected_option = None
    state.expires_at = now + timedelta(minutes=10)


def _is_greeting(text: str) -> bool:
    plain = "".join(char for char in normalize("NFD", text.casefold()) if not combining(char))
    return " ".join(plain.split()) in _GREETINGS


def _send_wialon_link(
    db: Session, state: WhatsAppAccessState, now: datetime, option: MenuOption | None
) -> None:
    if not allow_prompt(db, state, now):
        return
    settings = get_settings()
    nonce = (
        issue_link(db, state, now, option_key=option.key if option else "flotilla")
        if settings.WIALON_INGRESS_PUBLIC_URL
        else None
    )
    if nonce is None:
        _reply(db, state, "wialon_failure", now)
    elif option is None:
        _reply(db, state, "wialon_link", now, link=public_link(settings, nonce))
    else:
        _reply(
            db,
            state,
            "wialon_option_link",
            now,
            label=option.label.lower(),
            link=public_link(settings, nonce),
        )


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
            after_login="",
        )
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
    message_at = min(received_at, at)
    state.last_message_at = message_at if fresh else max(state.last_message_at, message_at)
    text = (body or "").strip()
    command = text.upper()
    if command == "BAJA":
        unsubscribe(db, state, at)
        _reset(state, at)
        state.expires_at = at
        _reply(db, state, "unsubscribe", at)
        return None

    parts = text.split(maxsplit=2)
    shortcut = bool(parts and parts[0].upper() == "ACCESO")
    wants_wialon = command == "ENTRAR" or (shortcut and len(parts) < 3)
    option = option_for(text)
    greeting = _is_greeting(text)
    auth = active_session(db, tenant_id, phone, at)
    if command == "SALIR":
        if auth is not None:
            auth.revoked_at = at
        _reset(state, at)
        _reply(db, state, "closed", at)
    elif command == "CANCELAR":
        _reset(state, at)
        _reply(db, state, "cancelled", at)
    elif option is not None and auth is not None:
        auth.last_message_at = max(auth.last_message_at or message_at, message_at)
        _reply(db, state, "option", at, after_login=option.after_login)
    elif wants_wialon or option is not None:
        _reset(state, at)
        _send_wialon_link(db, state, at, option)
    elif shortcut:
        if state.locked_until is not None and state.locked_until > at:
            return None
        if state.locked_until is not None or at >= state.window_started_at + timedelta(
            minutes=get_settings().WHATSAPP_ACCESS_WINDOW_MINUTES
        ):
            state.attempts = 0
            state.locked_until = None
            state.window_started_at = at
        _verify(db, state, parts[1], parts[2], at)
    elif greeting:
        _reset(state, at)
        _show_menu(db, state, "menu", at)
    elif auth is not None:
        auth.last_message_at = message_at
        return auth
    elif body is not None:
        _reset(state, at)
        _show_menu(db, state, "menu_invalido", at)
    db.flush()
    return None
