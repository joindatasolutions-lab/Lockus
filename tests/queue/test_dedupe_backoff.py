"""Idempotencia, jitter, reintentos, fencing y publicacion fuera de transaccion."""

import random
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine, func, select, update
from sqlalchemy.orm import Session

from lockus.core.config import Settings
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.queue.backoff import next_delay
from lockus.queue.claim import claim_batch
from lockus.queue.inbox import enqueue
from lockus.queue.outbox import fail
from lockus.queue.pubsub.fake import FakePublisher
from tests.support.factories import make_tenant


@pytest.mark.parametrize(
    "model,fields",
    [
        (InboxEvent, {"source": "meta"}),
        (OutboxEvent, {"kind": "notify_admin"}),
    ],
)
def test_dedupe_returns_existing_id_and_is_scoped_to_tenant(queue_engine: Engine, model, fields):
    with Session(queue_engine) as session:
        tenants = [make_tenant(session), make_tenant(session)]
        ids = []
        for tenant in tenants:
            params = dict(tenant_id=tenant.id, dedupe_key="same", payload={}, **fields)
            first = enqueue(session, model, **params)
            session.commit()
            assert enqueue(session, model, **params) == first
            session.commit()
            ids.append(first)
        assert ids[0] != ids[1]
        assert session.scalar(select(func.count()).select_from(model)) == len(tenants)


def test_full_jitter_seeded_bounds():
    settings = Settings(_env_file=None)
    rng, expected = random.Random(19), random.Random(19)
    for attempt in range(13):
        ceiling = min(
            settings.OUTBOX_BACKOFF_CAP_SECONDS, settings.OUTBOX_BACKOFF_BASE_SECONDS * 2**attempt
        )
        delay = next_delay(attempt, rng=rng, settings=settings)
        assert delay == expected.uniform(0, ceiling)
        assert 0 <= delay <= ceiling
    assert 0 <= next_delay(10**6, settings=settings) <= settings.OUTBOX_BACKOFF_CAP_SECONDS
    with pytest.raises(ValueError):
        next_delay(-1, settings=settings)


@pytest.mark.parametrize(
    "model,fields",
    [
        (InboxEvent, {"source": "meta"}),
        (OutboxEvent, {"kind": "notify_admin"}),
    ],
)
def test_fail_retries_then_dead_and_one_dlq_without_open_db_transaction(
    queue_engine: Engine, model, fields
):
    config = Settings(_env_file=None, OUTBOX_MAX_ATTEMPTS=2)

    class CheckingPublisher(FakePublisher):
        def publish(self, topic, data, attributes):
            assert queue_engine.pool.checkedout() == 0
            return super().publish(topic, data, attributes)

    publisher = CheckingPublisher()
    with Session(queue_engine) as session:
        tenant = make_tenant(session)
        event_id = enqueue(
            session, model, tenant_id=tenant.id, dedupe_key="retry", payload={}, **fields
        )
        session.commit()
    with Session(queue_engine) as session:
        row = claim_batch(session, model, 1, 60)[0]
        session.expunge_all()
        session.commit()
    before = datetime.now(UTC)
    assert fail(
        row, "provider_unavailable", publisher=publisher, settings=config, rng=random.Random(1)
    )
    assert publisher.messages == []
    with Session(queue_engine) as session:
        current = session.get(model, event_id)
        assert current.status == "pending" and current.locked_until is None
        assert current.available_at >= before
        session.execute(update(model).where(model.id == event_id).values(available_at=before))
        session.commit()
    with Session(queue_engine) as session:
        row = claim_batch(session, model, 1, 60)[0]
        assert row.attempts == config.OUTBOX_MAX_ATTEMPTS
        session.expunge_all()
        session.commit()
    assert fail(row, "provider_unavailable", publisher=publisher, settings=config)
    assert not fail(row, "provider_unavailable", publisher=publisher, settings=config)
    assert len(publisher.messages) == 1
    assert publisher.messages[0].topic == config.PUBSUB_TOPIC_DLQ
    with Session(queue_engine) as session:
        assert session.get(model, event_id).status == "dead"


@pytest.mark.parametrize(
    "model,fields",
    [(InboxEvent, {"source": "meta"}), (OutboxEvent, {"kind": "notify_admin"})],
)
def test_old_attempt_cannot_fail_new_lease(queue_engine: Engine, model, fields):
    with Session(queue_engine) as session:
        tenant = make_tenant(session)
        enqueue(
            session,
            model,
            tenant_id=tenant.id,
            dedupe_key="fencing",
            payload={},
            **fields,
        )
        session.commit()
        old = claim_batch(session, model, 1, 60)[0]
        session.expunge_all()
        session.commit()
        session.execute(update(model).values(locked_until=datetime.now(UTC) - timedelta(minutes=1)))
        session.commit()
        new = claim_batch(session, model, 1, 60)[0]
        session.expunge_all()
        session.commit()
    assert new.attempts == old.attempts + 1
    publisher = FakePublisher()
    config = Settings(_env_file=None, OUTBOX_MAX_ATTEMPTS=new.attempts)
    assert not fail(old, "stale_worker", publisher=publisher, settings=config)
    with Session(queue_engine) as session:
        assert session.get(model, new.id).status == "processing"
    assert fail(new, "handler_failed", publisher=publisher, settings=config)
    assert not fail(new, "handler_failed", publisher=publisher, settings=config)
    assert len(publisher.messages) == 1
    assert publisher.messages[0].topic == config.PUBSUB_TOPIC_DLQ
    with Session(queue_engine) as session:
        assert session.get(model, new.id).status == "dead"
