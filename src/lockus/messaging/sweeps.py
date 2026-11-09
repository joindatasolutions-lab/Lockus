"""Recover sends interrupted before the provider response was stored."""

from datetime import timedelta

from sqlalchemy import delete, func, update

from lockus.core.config import get_settings
from lockus.db.models.events import OutboundMessage
from lockus.db.models.whatsapp_access import WhatsAppAccessState
from lockus.db.session import session_scope
from lockus.queue.sweeps import sweep


@sweep("requeue-stale-sending")
def requeue_stale_sending() -> dict[str, int]:
    # If Meta accepted the original request before a crash, retry can duplicate it.
    with session_scope() as session:
        ids = list(
            session.scalars(
                update(OutboundMessage)
                .where(
                    OutboundMessage.status == "sending",
                    OutboundMessage.wamid.is_(None),
                    OutboundMessage.sending_started_at
                    < func.now() - timedelta(seconds=get_settings().SENDING_TIMEOUT_SECONDS),
                )
                .values(status="queued", sending_started_at=None)
                .returning(OutboundMessage.id)
            )
        )
    return {"requeued": len(ids)}


@sweep("purge-whatsapp-access")
def purge_whatsapp_access() -> dict[str, int]:
    """Drop sender addresses after 24 h of inactivity; inbox keys retain wamid dedupe."""
    with session_scope() as session:
        ids = list(
            session.scalars(
                delete(WhatsAppAccessState)
                .where(WhatsAppAccessState.last_message_at <= func.now() - timedelta(hours=24))
                .returning(WhatsAppAccessState.id)
            )
        )
    return {"purged": len(ids)}
