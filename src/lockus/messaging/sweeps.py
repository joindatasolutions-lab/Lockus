"""Recover sends interrupted before the provider response was stored."""

from datetime import timedelta

from sqlalchemy import func, update

from lockus.core.config import get_settings
from lockus.db.models.events import OutboundMessage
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
