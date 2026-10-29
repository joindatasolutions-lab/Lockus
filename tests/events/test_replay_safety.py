"""Un replay nunca encola destinatarios ajenos a numeros de prueba."""

import base64
import json
from datetime import UTC, datetime
from uuid import uuid7

import pytest
from sqlalchemy import select

from lockus.db.models.capture import TestNumber as AllowedNumber
from lockus.db.models.events import GpsEvent, OutboundMessage
from lockus.db.models.queue import InboxEvent
from lockus.ops.test_console import trace
from lockus.queue.inbox import drain_batch, enqueue
from lockus.queue.pubsub import get_publisher
from lockus.rules.engine import evaluate_rules
from lockus.services.event_worker import app as worker_app  # noqa: F401


@pytest.mark.db
def test_replay_only_enqueues_allowed_number(scenario) -> None:
    db, tenant, integration, unit, _, contact, _ = scenario
    now = datetime.now(UTC)
    event = GpsEvent(
        tenant_id=tenant.id,
        integration_id=integration.id,
        unit_id=unit.id,
        event_type="alarm",
        occurred_at=now,
    )
    db.add(event)
    db.flush()
    run_id = uuid7()
    assert evaluate_rules(db, event, now, test_run_id=run_id) == 0
    assert db.scalar(select(OutboundMessage.id)) is None
    db.add(AllowedNumber(tenant_id=tenant.id, phone_e164=contact.phone_e164))
    db.flush()
    assert evaluate_rules(db, event, now, test_run_id=run_id) == 1
    message = db.scalar(select(OutboundMessage))
    assert message is not None and message.test_run_id == run_id
    result = trace(db, tenant.id, event.id)
    assert result["messages"] == [{"id": message.id, "status": "queued"}]
    assert len(result["outbox"]) == 1


@pytest.mark.db
def test_replay_processes_repeated_external_events_separately(scenario) -> None:
    db, tenant, integration, _, _, contact, _ = scenario
    db.add(AllowedNumber(tenant_id=tenant.id, phone_e164=contact.phone_e164))
    run_id = uuid7()
    body = base64.b64encode(
        json.dumps(
            {
                "unit_id": "42",
                "event_type": "alarm",
                "occurred_at": datetime.now(UTC).isoformat(),
                "event_id": "synthetic-1",
            }
        ).encode()
    ).decode()
    for index in range(2):
        enqueue(
            db,
            InboxEvent,
            tenant_id=tenant.id,
            dedupe_key=f"test-replay-{index}",
            source="replay",
            integration_id=integration.id,
            test_run_id=run_id,
            payload={"body_base64": body, "content_type": "application/json"},
        )
    db.commit()
    assert drain_batch(InboxEvent, get_publisher()) == 2
    db.expire_all()
    messages = db.scalars(
        select(OutboundMessage).where(OutboundMessage.test_run_id == run_id)
    ).all()
    assert len(messages) == 2
