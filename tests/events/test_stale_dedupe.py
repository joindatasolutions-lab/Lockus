from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from lockus.db.models.events import GpsEvent, OutboundMessage
from lockus.db.models.queue import OutboxEvent
from lockus.rules.engine import evaluate_rules


@pytest.mark.db
def test_stale_and_deduplication(scenario):
    db, tenant, integration, unit, *_ = scenario
    now = datetime.now(UTC)
    event = GpsEvent(
        tenant_id=tenant.id,
        integration_id=integration.id,
        unit_id=unit.id,
        event_type="alarm",
        occurred_at=now - timedelta(hours=1),
    )
    db.add(event)
    db.flush()
    assert evaluate_rules(db, event, now) == 0
    db.flush()
    assert evaluate_rules(db, event, now) == 0
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1
    message = db.scalar(select(OutboundMessage))
    assert message is not None and (message.status, message.failure_code) == ("expired", "stale")
    assert db.scalar(select(OutboxEvent.status)) == "done"


@pytest.mark.db
def test_cooldown_is_per_rule_contact_and_unit(scenario):
    db, tenant, integration, unit, _, _, rule = scenario
    rule.cooldown_seconds = 300
    now = datetime.now(UTC)
    first = GpsEvent(
        tenant_id=tenant.id,
        integration_id=integration.id,
        unit_id=unit.id,
        event_type="alarm",
        occurred_at=now,
    )
    second = GpsEvent(
        tenant_id=tenant.id,
        integration_id=integration.id,
        unit_id=unit.id,
        event_type="alarm",
        occurred_at=now,
    )
    db.add_all([first, second])
    db.flush()
    assert evaluate_rules(db, first, now) == 1
    db.flush()
    assert evaluate_rules(db, second, now) == 0
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 1
