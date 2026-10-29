import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select

from lockus.db.models.events import GpsEvent, OutboundMessage
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.queue.inbox import drain_batch
from lockus.queue.pubsub import get_publisher
from lockus.queue.pubsub.fake import FakePublisher
from lockus.services.event_worker import app as worker_app  # noqa: F401
from lockus.services.ingress import app
from tests.support.client import make_client


@pytest.mark.db
@pytest.mark.asyncio
async def test_worker_processes_event_and_notifies(scenario):
    db, _, integration, unit, *_ = scenario
    publisher = get_publisher()
    assert isinstance(publisher, FakePublisher)
    publisher.messages.clear()
    payload = {
        "_synthetic": True,
        "unit_id": "42",
        "event_type": "alarm",
        "occurred_at": datetime.now(UTC).isoformat(),
        "lat": "19.4",
        "lon": "-99.1",
    }
    async with make_client(app) as client:
        assert (
            await client.post(
                f"/webhooks/wialon/{integration.id}",
                params={"k": "synthetic-secret"},
                content=json.dumps(payload).encode(),
                headers={"content-type": "application/json"},
            )
        ).status_code == 200
    assert drain_batch(InboxEvent, publisher) == 1
    db.expire_all()
    event = db.scalar(select(GpsEvent))
    assert event is not None and event.unit_id == unit.id and event.event_type == "alarm"
    assert event.lat == Decimal("19.4") and event.lon == Decimal("-99.1")
    assert event.occurred_at == datetime.fromisoformat(payload["occurred_at"])
    assert db.scalar(select(InboxEvent.status)) == "processed"
    assert db.scalar(select(OutboundMessage.status)) == "queued"
    assert db.scalar(select(OutboxEvent.status)) == "pending"
    assert len([m for m in publisher.messages if m.topic == "lockus-outbound-events"]) == 1


@pytest.mark.db
@pytest.mark.asyncio
async def test_unknown_unit_is_ignored(scenario):
    db, _, integration, *_ = scenario
    publisher = get_publisher()
    payload = {
        "_synthetic": True,
        "unit_id": "unknown",
        "event_type": "alarm",
        "occurred_at": datetime.now(UTC).isoformat(),
    }
    async with make_client(app) as client:
        response = await client.post(
            f"/webhooks/wialon/{integration.id}",
            params={"k": "synthetic-secret"},
            content=json.dumps(payload).encode(),
            headers={"content-type": "application/json"},
        )
        assert response.status_code == 200
    assert drain_batch(InboxEvent, publisher) == 1
    db.expire_all()
    inbox = db.scalar(select(InboxEvent))
    assert inbox is not None and (inbox.status, inbox.last_error) == ("ignored", "unknown_unit")
    assert db.scalar(select(GpsEvent)) is None
