"""Monotonic delivery state transitions."""

from datetime import datetime

from lockus.db.models.events import OutboundMessage

RANK = {"queued": 0, "sending": 1, "sent": 2, "delivered": 3, "read": 4}
TERMINAL = {"failed", "expired", "blocked_by_budget"}


def apply_status(message: OutboundMessage, status: str, at: datetime) -> None:
    if message.status in TERMINAL:
        return
    if status == "failed":
        message.status = "failed"
        message.failure_code = "provider_failed"
        return
    if status not in RANK or RANK[status] <= RANK.get(message.status, -1):
        return
    message.status = status
    if status == "sent":
        message.sent_at = at
    elif status == "delivered":
        message.delivered_at = at
    elif status == "read":
        message.read_at = at
