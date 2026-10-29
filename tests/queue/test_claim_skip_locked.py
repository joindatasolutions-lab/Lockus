"""Reclamos concurrentes sobre conexiones PostgreSQL distintas, sin mocks SQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.queue.claim import claim_batch
from lockus.queue.inbox import enqueue
from tests.support.factories import make_tenant


@pytest.mark.parametrize(
    "model,fields",
    [
        (InboxEvent, {"source": "wialon"}),
        (OutboxEvent, {"kind": "notify_admin"}),
    ],
)
def test_two_connections_skip_each_others_uncommitted_claims(queue_engine: Engine, model, fields):
    with Session(queue_engine) as session:
        tenant = make_tenant(session)
        expected = {
            enqueue(session, model, tenant_id=tenant.id, dedupe_key=str(i), payload={}, **fields)
            for i in range(20)
        }
        session.commit()
    claimed = Barrier(2, timeout=20)

    def worker():
        with Session(queue_engine) as session:
            session.execute(text("SET LOCAL statement_timeout = 10000"))
            backend = session.scalar(text("SELECT pg_backend_pid()"))
            rows = claim_batch(session, model, 10, 60)
            result = {row.id for row in rows}
            assert all(row.status == "processing" and row.attempts == 1 for row in rows)
            # Ambos mantienen sus locks sin commit hasta que el otro haya reclamado.
            claimed.wait()
            session.commit()
            return backend, result

    with ThreadPoolExecutor(max_workers=2) as executor:
        first, second = [
            future.result() for future in [executor.submit(worker), executor.submit(worker)]
        ]
    assert first[0] != second[0]
    assert first[1].isdisjoint(second[1])
    assert first[1] | second[1] == expected
    assert len(first[1]) == len(second[1]) == 10


@pytest.mark.parametrize(
    "model,fields",
    [(InboxEvent, {"source": "replay"}), (OutboxEvent, {"kind": "notify_admin"})],
)
def test_lease_recovery_and_future_pending_rows(queue_engine: Engine, model, fields):
    now = datetime.now(UTC)
    with Session(queue_engine) as session:
        tenant = make_tenant(session)
        for key, values in {
            "stale": {
                "status": "processing",
                "attempts": 2,
                "locked_until": now - timedelta(minutes=1),
            },
            "leased": {"status": "processing", "locked_until": now + timedelta(hours=1)},
            "future": {"available_at": now + timedelta(hours=1)},
            "dead": {"status": "dead"},
            "ignored": {"status": "ignored"},
        }.items():
            enqueue(
                session,
                model,
                tenant_id=tenant.id,
                dedupe_key=key,
                payload={},
                **values,
                **fields,
            )
        session.commit()
    with Session(queue_engine) as session:
        rows = claim_batch(session, model, 20, 60)
        assert [(row.dedupe_key, row.attempts) for row in rows] == [("stale", 3)]
        assert rows[0].locked_until > now
        session.rollback()
    with Session(queue_engine) as session:
        assert session.scalar(select(model.attempts).where(model.dedupe_key == "stale")) == 2
