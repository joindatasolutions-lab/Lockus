"""Operaciones de prueba acotadas por organizacion."""

import uuid
from contextlib import suppress
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.core.problems import Problem
from lockus.db.models.capture import TestNumber, TestRun, WialonRawPayload
from lockus.db.models.events import GpsEvent, OutboundMessage
from lockus.db.models.finops import UsageEvent
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.queue.inbox import enqueue
from lockus.queue.pubsub import get_publisher
from lockus.security.meta_payload import seal_meta_item


def wake_worker(identifier: UUID) -> None:
    """Publicar solo despues del commit; los eventos permanecen en la cola si falla."""
    with suppress(Exception):
        get_publisher().publish(get_settings().PUBSUB_TOPIC_INBOUND, str(identifier).encode(), {})


def replay(
    db: Session, tenant: UUID, actor: UUID, integration: UUID, ids: list[UUID]
) -> tuple[UUID, int]:
    if not ids or len(ids) != len(set(ids)):
        raise Problem(422, "validation_error")
    rows = list(
        db.scalars(
            select(WialonRawPayload).where(
                WialonRawPayload.tenant_id == tenant,
                WialonRawPayload.integration_id == integration,
                WialonRawPayload.id.in_(ids),
            )
        )
    )
    if len(rows) != len(ids):
        raise Problem(404, "not_found")
    run = TestRun(tenant_id=tenant, kind="replay", started_by=actor)
    db.add(run)
    db.flush()
    for row in rows:
        body = row.payload.get("body_base64")
        if not isinstance(body, str) or not row.content_type:
            raise Problem(422, "invalid_capture")
        enqueue(
            db,
            InboxEvent,
            tenant_id=tenant,
            dedupe_key=f"replay:{run.id}:{row.id}",
            source="replay",
            integration_id=integration,
            test_run_id=run.id,
            payload={
                "body_base64": body,
                "content_type": row.content_type,
                "raw_payload_id": str(row.id),
            },
        )
    return run.id, len(rows)


def simulate(db: Session, tenant: UUID, actor: UUID, phone: str, body: str) -> UUID:
    allowed = db.scalar(
        select(TestNumber.id).where(
            TestNumber.tenant_id == tenant,
            TestNumber.phone_e164 == phone,
            TestNumber.is_active.is_(True),
        )
    )
    if allowed is None:
        raise Problem(403, "forbidden")
    run = TestRun(tenant_id=tenant, kind="simulate_inbound", started_by=actor)
    db.add(run)
    db.flush()
    msgid = f"test-{uuid.uuid7()}"
    enqueue(
        db,
        InboxEvent,
        tenant_id=tenant,
        dedupe_key=msgid,
        source="meta",
        test_run_id=run.id,
        payload={
            "kind": "messages",
            **seal_meta_item(
                {
                    "id": msgid,
                    "from": phone.lstrip("+"),
                    "timestamp": str(int(datetime.now(UTC).timestamp())),
                    "type": "text",
                    "text": {"body": body},
                }
            ),
        },
    )
    return run.id


def run_result(db: Session, tenant: UUID, identifier: UUID) -> dict[str, object]:
    run = db.scalar(select(TestRun).where(TestRun.tenant_id == tenant, TestRun.id == identifier))
    if run is None:
        raise Problem(404, "not_found")
    counts = dict(
        db.execute(
            select(OutboundMessage.status, func.count())
            .where(OutboundMessage.tenant_id == tenant, OutboundMessage.test_run_id == identifier)
            .group_by(OutboundMessage.status)
        ).all()
    )
    cost = db.scalar(
        select(func.coalesce(func.sum(UsageEvent.cost_estimated_usd), 0)).where(
            UsageEvent.tenant_id == tenant, UsageEvent.test_run_id == identifier
        )
    )
    inbox_states = list(
        db.scalars(
            select(InboxEvent.status).where(
                InboxEvent.tenant_id == tenant, InboxEvent.test_run_id == identifier
            )
        )
    )
    status = run.status
    if inbox_states:
        status = (
            "failed"
            if any(state in ("failed", "dead") for state in inbox_states)
            else "completed"
            if all(state in ("processed", "ignored") for state in inbox_states)
            else "running"
        )
    return {
        "test_run_id": identifier,
        "status": status,
        "outbound_by_status": counts,
        "cost_estimated_usd": cost,
    }


def trace(db: Session, tenant: UUID, identifier: UUID) -> dict[str, object]:
    event = db.scalar(
        select(GpsEvent).where(GpsEvent.tenant_id == tenant, GpsEvent.id == identifier)
    )
    if event is None:
        raise Problem(404, "not_found")
    messages = db.execute(
        select(OutboundMessage.id, OutboundMessage.status).where(
            OutboundMessage.tenant_id == tenant, OutboundMessage.gps_event_id == identifier
        )
    ).all()
    inbox = (
        db.scalar(
            select(InboxEvent).where(
                InboxEvent.tenant_id == tenant, InboxEvent.id == event.inbox_event_id
            )
        )
        if event.inbox_event_id
        else None
    )
    message_ids = [str(row.id) for row in messages]
    outbox = (
        list(
            db.scalars(
                select(OutboxEvent).where(
                    OutboxEvent.tenant_id == tenant,
                    OutboxEvent.payload["outbound_message_id"].astext.in_(message_ids),
                )
            )
        )
        if message_ids
        else []
    )
    usage = (
        list(
            db.scalars(
                select(UsageEvent).where(
                    UsageEvent.tenant_id == tenant,
                    UsageEvent.source_type == "outbound_message",
                    UsageEvent.source_id.in_([row.id for row in messages]),
                )
            )
        )
        if messages
        else []
    )
    return {
        "gps_event_id": identifier,
        "inbox_event_id": event.inbox_event_id,
        "inbox_status": inbox.status if inbox else None,
        "raw_payload_id": event.raw_payload_id,
        "messages": [{"id": row.id, "status": row.status} for row in messages],
        "outbox": [{"id": row.id, "status": row.status} for row in outbox],
        "usage": [
            {
                "source_id": row.source_id,
                "cost_estimated_usd": row.cost_estimated_usd,
                "cost_status": row.cost_status,
            }
            for row in usage
        ],
    }
