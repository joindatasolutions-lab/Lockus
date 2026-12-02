"""La geocerca de Wialon llega al mensaje como parametro de plantilla (D16)."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from lockus.db.models.events import GpsEvent, MessageTemplate, OutboundMessage
from lockus.rules.engine import evaluate_rules
from lockus.rules.render import GEOFENCE_FALLBACK


@pytest.mark.db
@pytest.mark.parametrize("geofence", ["LIBERTY", None])
def test_geofence_reaches_rendered_message(scenario, geofence):
    db, tenant, integration, unit, _, _, rule = scenario
    template = db.scalar(select(MessageTemplate).where(MessageTemplate.id == rule.template_id))
    assert template is not None
    template.body_preview = "La unidad {{1}} llego a {{2}}."
    template.param_names = ["unidad", "geocerca"]
    rule.event_type = "entrada_geocerca"
    rule.param_bindings = ["unit.name", "event.geofence"]
    now = datetime.now(UTC)
    event = GpsEvent(
        tenant_id=tenant.id,
        integration_id=integration.id,
        unit_id=unit.id,
        event_type="entrada_geocerca",
        occurred_at=now,
        geofence=geofence,
    )
    db.add(event)
    db.flush()
    assert evaluate_rules(db, event, now) == 1
    message = db.scalar(select(OutboundMessage))
    assert message is not None
    expected = geofence or GEOFENCE_FALLBACK
    assert message.params == [unit.name, expected]
    assert message.body_rendered == f"La unidad {unit.name} llego a {expected}."
    stored = db.scalar(select(GpsEvent.geofence).where(GpsEvent.id == event.id))
    assert stored == geofence
