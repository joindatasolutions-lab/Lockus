"""Pruebas de normalizacion y presentacion con datos sinteticos."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from lockus.db.models.wialon import WialonIntegration
from lockus.rules.ingest import parse_wialon_push
from lockus.rules.render import GEOFENCE_FALLBACK, render_parameters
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
    for geofence, expected in (
        ("LIBERTY", "LIBERTY"),
        (None, GEOFENCE_FALLBACK),
        ("  ", GEOFENCE_FALLBACK),
    ):
        assert render_parameters(
            ["unit.name", "event.geofence"],
            unit_name="Unidad",
            event_type="entrada_geocerca",
            occurred_at=now,
            address=None,
            speed_kmh=None,
            customer_name="Cliente",
            geofence=geofence,
        ) == ["Unidad", expected]
    assert not is_stale(now - timedelta(seconds=1800), now, 1800)
    assert is_stale(now - timedelta(seconds=1801), now, 1800)


def test_mapping_validation() -> None:
    from pydantic import ValidationError

    from lockus.domain.wialon_integrations import IntegrationPatch

    assert IntegrationPatch(field_mapping={"_timezone": "UTC", "unit_id": "vehicle"})
    assert IntegrationPatch(field_mapping={"geofence": "geocerca"})
    for mapping in ({"unknown": "x"}, {"unit_id": 42}, {"_timezone": "Invalid/Zone"}):
        with pytest.raises(ValidationError):
            IntegrationPatch(field_mapping=mapping)


def test_real_wialon_form_with_units_in_speed() -> None:
    integration = WialonIntegration(
        field_mapping={
            "unit_name": "unidad",
            "event_type": "tipo",
            "occurred_at": "hora",
            "speed_kmh": "velocidad",
            "address": "ubicacion",
            "_timezone": "America/Mexico_City",
            "_time_format": "%d.%m.%Y %H:%M:%S",
        }
    )
    body = (
        b"unidad=ARS04&tipo=velocidad&hora=03%2E11%2E2026%2015%3A45%3A00"
        b"&velocidad=43%20km%2Fh&ubicacion=Avenida%20Benito%20Ju%C3%A1rez%20214"
    )
    event = parse_wialon_push(
        integration, "POST", {}, body, "application/x-www-form-urlencoded; charset=utf-8"
    )
    assert event.unit_name == "ARS04" and event.event_type == "velocidad"
    assert event.occurred_at == datetime(2026, 11, 3, 21, 45, tzinfo=UTC)
    assert event.speed_kmh == Decimal("43")
    assert event.address == "Avenida Benito Juárez 214"
    assert event.geofence is None
    con_geocerca = WialonIntegration(
        field_mapping={**integration.field_mapping, "geofence": "geocerca"}
    )
    llegada = parse_wialon_push(
        con_geocerca,
        "POST",
        {},
        body.replace(b"tipo=velocidad", b"tipo=entrada_geocerca") + b"&geocerca=LIBERTY",
        "application/x-www-form-urlencoded",
    )
    assert (llegada.event_type, llegada.geofence) == ("entrada_geocerca", "LIBERTY")
    for texto, esperado in (
        ("0 km/h", Decimal("0")),
        ("45,5 km/h", Decimal("45.5")),
        ("7", Decimal("7")),
    ):
        sin_unidad = body.replace(
            b"43%20km%2Fh", texto.replace(" ", "%20").replace("/", "%2F").encode()
        )
        assert (
            parse_wialon_push(
                integration, "POST", {}, sin_unidad, "application/x-www-form-urlencoded"
            ).speed_kmh
            == esperado
        )
    with pytest.raises(Exception, match="invalid speed_kmh"):
        parse_wialon_push(
            integration,
            "POST",
            {},
            body.replace(b"43%20km%2Fh", b"rapido"),
            "application/x-www-form-urlencoded",
        )
