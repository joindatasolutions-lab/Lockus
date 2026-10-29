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


def test_naive_datetime_rejected() -> None:
    with pytest.raises(ValueError):
        parse_wialon_push(
            WialonIntegration(field_mapping={}),
            "GET",
            {"unit_id": "42", "event_type": "alarm", "occurred_at": "2026-10-29T12:00:00"},
            b"",
            "",
        )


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
