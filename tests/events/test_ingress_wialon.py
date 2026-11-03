import json
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select

from lockus.db.models.capture import WialonRawPayload
from lockus.db.models.queue import InboxEvent
from lockus.services.ingress import app
from tests.support.client import make_client


@pytest.mark.db
@pytest.mark.asyncio
async def test_authentication_and_deduplication(scenario):
    db, _, integration, *_ = scenario
    payload = {
        "_synthetic": True,
        "unit_id": "42",
        "event_type": "alarm",
        "occurred_at": datetime.now(UTC).isoformat(),
        "lat": "19.4",
        "lon": "-99.1",
    }
    async with make_client(app) as client:
        path = f"/webhooks/wialon/{integration.id}"
        assert (await client.post(path, params={"k": "wrong"}, json=payload)).status_code == 401
        assert db.scalar(select(func.count()).select_from(InboxEvent)) == 0
        assert db.scalar(select(func.count()).select_from(WialonRawPayload)) == 0
        for _ in range(3):
            response = await client.post(
                path,
                params={"k": "synthetic-secret"},
                content=json.dumps(payload).encode(),
                headers={"content-type": "application/json"},
            )
            assert response.status_code == 200
        response = await client.post(
            path,
            params={"k": "synthetic-secret"},
            content=json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(),
            headers={"content-type": "application/json"},
        )
        assert response.status_code == 200
        assert db.scalar(select(func.count()).select_from(InboxEvent)) == 1


@pytest.mark.db
@pytest.mark.asyncio
async def test_raw_fallback_and_failure(scenario, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError

    import lockus.services.ingress as ingress
    from lockus.core.config import get_settings
    from lockus.queue.pubsub import get_publisher
    from lockus.queue.pubsub.fake import FakePublisher

    _, _, integration, *_ = scenario
    publisher = get_publisher()
    assert isinstance(publisher, FakePublisher)
    publisher.messages.clear()

    def broken(*args, **kwargs):
        raise SQLAlchemyError("synthetic")

    monkeypatch.setattr(ingress, "persist", broken)
    async with make_client(app) as client:
        path = f"/webhooks/wialon/{integration.id}"
        response = await client.post(path, params={"k": "synthetic-secret"}, content=b"{}")
        assert response.status_code == 200
        assert publisher.messages[-1].topic == get_settings().PUBSUB_TOPIC_INBOUND_RAW
        monkeypatch.setattr(publisher, "publish", broken)
        response = await client.post(path, params={"k": "synthetic-secret"}, content=b"{}")
        assert response.status_code == 503


@pytest.mark.db
@pytest.mark.asyncio
async def test_get_capture_and_dedupe(scenario):
    db, _, integration, *_ = scenario
    async with make_client(app) as client:
        path = f"/webhooks/wialon/{integration.id}"
        for unit in ("42", "42", "43"):
            response = await client.get(path, params={"k": "synthetic-secret", "unit_id": unit})
            assert response.status_code == 200
    rows = list(db.scalars(select(InboxEvent)))
    captures = list(db.scalars(select(WialonRawPayload)))
    assert len(rows) == 2
    assert {row.payload["query"]["unit_id"] for row in rows} == {"42", "43"}
    assert all(row.payload["method"] == "GET" and "k" not in row.payload["query"] for row in rows)
    assert all("k" not in raw.payload["query"] for raw in captures)


@pytest.mark.db
@pytest.mark.asyncio
async def test_invalid_event_has_visible_reason(scenario):
    import lockus.services.event_worker  # noqa: F401
    from lockus.queue.inbox import drain_batch
    from lockus.queue.pubsub import get_publisher

    db, _, integration, *_ = scenario
    async with make_client(app) as client:
        response = await client.post(
            f"/webhooks/wialon/{integration.id}",
            params={"k": "synthetic-secret"},
            json={"unit_id": "42"},
        )
        assert response.status_code == 200
    drain_batch(InboxEvent, get_publisher())
    db.expire_all()
    row = db.scalar(select(InboxEvent))
    assert row is not None and row.status in ("pending", "failed", "dead")
    assert row.last_error == "missing occurred_at"
    assert db.scalar(select(func.count()).select_from(WialonRawPayload)) == 1
