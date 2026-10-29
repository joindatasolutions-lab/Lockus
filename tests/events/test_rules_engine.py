from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from lockus.db.models.customers import ConsentRecord
from lockus.db.models.events import GpsEvent, OutboundMessage
from lockus.db.models.queue import OutboxEvent
from lockus.rules.engine import evaluate_rules


@pytest.mark.db
@pytest.mark.parametrize("decision", ["opt_out", "absent"])
def test_consent_required(scenario, decision):
    db, tenant, integration, unit, _, contact, _ = scenario
    now = datetime.now(UTC)
    if decision == "opt_out":
        db.add(
            ConsentRecord(
                tenant_id=tenant.id,
                contact_id=contact.id,
                decision="opt_out",
                source="admin_import",
                occurred_at=now,
            )
        )
    else:
        now -= timedelta(days=2)
    event = GpsEvent(
        tenant_id=tenant.id,
        integration_id=integration.id,
        unit_id=unit.id,
        event_type="alarm",
        occurred_at=now,
    )
    db.add(event)
    db.flush()
    assert evaluate_rules(db, event, now) == 0
    assert db.scalar(select(func.count()).select_from(OutboxEvent)) == 0
    assert db.scalar(select(func.count()).select_from(OutboundMessage)) == 0
