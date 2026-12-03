"""Queue fixed replies within the sender access window."""

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.db.models.events import OutboundMessage
from lockus.db.models.queue import OutboxEvent
from lockus.db.models.whatsapp_access import WhatsAppAccessState

TEXTS: dict[str, str] = json.loads(
    Path(__file__).with_name("access_texts.json").read_text(encoding="utf-8")
)["es-MX"]


def allow_prompt(db: Session, state: WhatsAppAccessState, now: datetime) -> bool:
    # The caller holds the sender state lock. The worker also rechecks the delivery window.
    if not now - timedelta(hours=24) < state.last_message_at <= now:
        return False
    is_notice = OutboundMessage.body_rendered == TEXTS["access_limit"]
    prompts, notices = db.execute(
        select(func.count().filter(~is_notice), func.count().filter(is_notice)).where(
            OutboundMessage.tenant_id == state.tenant_id,
            OutboundMessage.authentication.is_(True),
            OutboundMessage.destination_phone_e164 == state.phone_e164,
            OutboundMessage.created_at > now - timedelta(hours=24),
        )
    ).one()
    state.access_prompts = prompts
    if prompts < get_settings().WHATSAPP_ACCESS_PROMPTS_PER_DAY:
        return True
    if not notices:
        _enqueue(db, state, TEXTS["access_limit"], now)
    return False


def reply(
    db: Session, state: WhatsAppAccessState, key: str, now: datetime, **values: str | int
) -> None:
    if allow_prompt(db, state, now):
        _enqueue(db, state, TEXTS[key].format(**values).strip(), now)
        state.access_prompts += 1


def _enqueue(db: Session, state: WhatsAppAccessState, body: str, now: datetime) -> None:
    message_id = uuid.uuid7()
    db.add(
        OutboundMessage(
            id=message_id,
            created_at=now,
            tenant_id=state.tenant_id,
            destination_phone_e164=state.phone_e164,
            authentication=True,
            kind="text",
            category="service",
            body_rendered=body,
            params=[],
            status="queued",
        )
    )
    db.add(
        OutboxEvent(
            tenant_id=state.tenant_id,
            dedupe_key=f"access:{message_id}",
            kind="send_message",
            payload={"outbound_message_id": str(message_id)},
        )
    )
