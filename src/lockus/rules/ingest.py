"""Normalizacion de notificaciones Wialon; el mapeo real es configurable."""

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from urllib.parse import parse_qs

from lockus.db.models.wialon import WialonIntegration


@dataclass(frozen=True)
class CanonicalEvent:
    unit_id: str | None
    unit_name: str | None
    event_type: str
    occurred_at: datetime
    lat: Decimal | None
    lon: Decimal | None
    speed_kmh: Decimal | None
    address: str | None
    event_id: str | None


def parse_wialon_push(
    integration: WialonIntegration,
    method: str,
    query: dict[str, str],
    body: bytes,
    content_type: str,
) -> CanonicalEvent:
    if method.upper() == "GET":
        data: dict[str, object] = dict(query)
    elif content_type.split(";", 1)[0].strip().lower() == "application/x-www-form-urlencoded":
        data = {key: values[-1] for key, values in parse_qs(body.decode()).items()}
    else:
        parsed = json.loads(body)
        if not isinstance(parsed, dict):
            raise ValueError("Expected a JSON object")
        data = parsed

    def field(name: str) -> object:
        source = integration.field_mapping.get(name, name)
        if not isinstance(source, str):
            raise ValueError("Invalid field mapping")
        return data.get(source)

    def optional_string(name: str) -> str | None:
        value = field(name)
        return None if value is None or value == "" else str(value)

    def number(name: str) -> Decimal | None:
        value = optional_string(name)
        return None if value is None else Decimal(value)

    raw_time = optional_string("occurred_at")
    event_type = optional_string("event_type")
    unit_id = optional_string("unit_id")
    unit_name = optional_string("unit_name")
    if not raw_time or not event_type or not (unit_id or unit_name):
        raise ValueError("Missing required event fields")
    try:
        occurred_at = datetime.fromtimestamp(float(raw_time), UTC)
    except ValueError:
        occurred_at = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
        if occurred_at.tzinfo is None:
            raise ValueError("occurred_at requires a timezone") from None
        occurred_at = occurred_at.astimezone(UTC)
    return CanonicalEvent(
        unit_id=unit_id,
        unit_name=unit_name,
        event_type=event_type,
        occurred_at=occurred_at,
        lat=number("lat"),
        lon=number("lon"),
        speed_kmh=number("speed_kmh"),
        address=optional_string("address"),
        event_id=optional_string("event_id"),
    )
