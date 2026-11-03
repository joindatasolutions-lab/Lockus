"""Replay captured, redacted payloads through the existing inbox."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.models.capture import TestRun, WialonRawPayload
from lockus.db.models.queue import InboxEvent
from lockus.queue.inbox import enqueue


def replay_raw_payloads(
    session: Session, integration_id: UUID, payload_ids: list[UUID], test_run: TestRun
) -> None:
    session.add(test_run)
    session.flush()
    rows = list(
        session.scalars(
            select(WialonRawPayload).where(
                WialonRawPayload.tenant_id == test_run.tenant_id,
                WialonRawPayload.integration_id == integration_id,
                WialonRawPayload.id.in_(payload_ids),
            )
        )
    )
    if len(rows) != len(set(payload_ids)):
        raise ValueError("Capture not found")
    for row in rows:
        enqueue(
            session,
            InboxEvent,
            tenant_id=test_run.tenant_id,
            dedupe_key=f"replay:{test_run.id}:{row.id}",
            payload={"content_type": row.content_type or "", **row.payload},
            source="replay",
            integration_id=integration_id,
            test_run_id=test_run.id,
        )
    test_run.status = "completed"
    test_run.finished_at = datetime.now(UTC)
    test_run.summary = {"payloads": len(rows)}
