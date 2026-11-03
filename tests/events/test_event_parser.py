"""Pruebas de normalizacion y presentacion con datos sinteticos."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from lockus.db.models.wialon import WialonIntegration
from lockus.rules.ingest import parse_wialon_push
from lockus.rules.render import render_parameters
from lockus.rules.stale import is_stale


def test_json_mapping() -> None:
    body = Path("tests/events/fixtures/wialon_push.json").read_bytes()
    assert json.loads(body)["_synthetic"] is True
    event = parse_wialon_push(
        WialonIntegration(field_mapping={"unit_id": "vehicle"}),
        "POST",
        {},
        body,
        "application/json",
    )
    assert (event.unit_id, event.event_type) == ("unit-42", "speeding")
    assert event.occurred_at == datetime(2026, 10, 29, 12, tzinfo=UTC)
    assert (event.lat, event.lon) == (Decimal("19.432608"), Decimal("-99.133209"))


def test_form_and_get() -> None:
    integration = WialonIntegration(field_mapping={})
    form = b"unit_id=42&event_type=alarm&occurred_at=0"
    a = parse_wialon_push(integration, "POST", {}, form, "application/x-www-form-urlencoded")
    b = parse_wialon_push(
        integration, "GET", {"unit_id": "42", "event_type": "alarm", "occurred_at": "0"}, b"", ""
    )
    assert a == b
    assert a.occurred_at == datetime(1970, 1, 1, tzinfo=UTC)


def test_naive_datetime_and_milliseconds() -> None:
    integration = WialonIntegration(field_mapping={"_timezone": "America/Mexico_City"})
    query = {
        "unit_id": "42",
        "event_type": "alarm",
        "occurred_at": "2026-10-29 12:00:00",
        "speed_kmh": "12,5",
    }
    event = parse_wialon_push(integration, "GET", query, b"", "")
    assert event.occurred_at == datetime(2026, 10, 29, 18, tzinfo=UTC)
    assert event.speed_kmh == Decimal("12.5")
    query["occurred_at"] = "1000000000000"
    assert parse_wialon_push(
        integration, "GET", query, b"", ""
    ).occurred_at == datetime.fromtimestamp(1000000000, UTC)


def test_render_and_stale_boundary() -> None:
    now = datetime(2026, 10, 29, 12, tzinfo=UTC)
    assert render_parameters(
        ["event.occurred_at", "unit.name", "event.address"],
        unit_name="Unidad",
        event_type="alarm",
        occurred_at=now,
        address=None,
        speed_kmh=None,
        customer_name="Cliente",
    ) == ["29/10/2026 06:00", "Unidad", ""]
    assert not is_stale(now - timedelta(seconds=1800), now, 1800)
    assert is_stale(now - timedelta(seconds=1801), now, 1800)


def test_mapping_validation() -> None:
    from pydantic import ValidationError

    from lockus.domain.wialon_integrations import IntegrationPatch

    assert IntegrationPatch(field_mapping={"_timezone": "UTC", "unit_id": "vehicle"})
    for mapping in ({"unknown": "x"}, {"unit_id": 42}, {"_timezone": "Invalid/Zone"}):
        with pytest.raises(ValidationError):
            IntegrationPatch(field_mapping=mapping)
