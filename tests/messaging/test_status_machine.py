from datetime import UTC, datetime

from lockus.db.models.events import OutboundMessage
from lockus.messaging.statuses import apply_status


def test_delivery_never_regresses_and_failure_is_terminal() -> None:
    message = OutboundMessage(status="sent")
    now = datetime.now(UTC)
    apply_status(message, "delivered", now)
    apply_status(message, "read", now)
    apply_status(message, "delivered", now)
    assert message.status == "read"
    apply_status(message, "failed", now)
    apply_status(message, "read", now)
    assert message.status == "failed"
