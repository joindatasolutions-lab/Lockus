"""Queue fixed replies within the sender access window."""

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from lockus.db.models.events import OutboundMessage
from lockus.db.models.queue import OutboxEvent
from lockus.db.models.whatsapp_access import WhatsAppAccessState

TEXTS: dict[str, str] = json.loads(
    Path(__file__).with_name("access_texts.json").read_text(encoding="utf-8")
)["es-MX"]


def reply(
    db: Session, state: WhatsAppAccessState, key: str, now: datetime, **values: str | int
) -> None:
    # The worker also rechecks the delivery window.
    if not now - timedelta(hours=24) < state.last_message_at <= now:
        return
    body = TEXTS[key].format(**values).strip()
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
