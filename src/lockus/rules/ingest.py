"""Normalizacion de notificaciones Wialon; el mapeo real es configurable."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from lockus.core.problems import WialonParseError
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
    geofence: str | None = None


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
        try:
            data = {key: values[-1] for key, values in parse_qs(body.decode()).items()}
        except UnicodeDecodeError:
            raise WialonParseError("invalid form encoding") from None
    else:
        try:
            parsed = json.loads(body)
        except ValueError, UnicodeDecodeError:
            raise WialonParseError("invalid JSON") from None
        if not isinstance(parsed, dict):
            raise WialonParseError("expected JSON object")
        data = parsed

    def field(name: str) -> object:
        source = integration.field_mapping.get(name, name)
        if not isinstance(source, str):
            raise WialonParseError("invalid field mapping")
        return data.get(source)

    def optional_string(name: str) -> str | None:
        value = field(name)
        return None if value is None or value == "" else str(value)

    def number(name: str) -> Decimal | None:
        value = optional_string(name)
        if value is None:
            return None
        try:
            # Wialon escribe la velocidad con unidad ("45 km/h"): se toma el primer numero.
            match = re.match(r"\s*([+-]?\d+(?:[.,]\d+)?)(?:\s*[^\d\s.,].*)?$", value)
            if match is None:
                raise InvalidOperation
            result = Decimal(match.group(1).replace(",", "."))
            if not result.is_finite():
                raise InvalidOperation
            return result
        except InvalidOperation:
            raise WialonParseError(f"invalid {name}") from None

    raw_time = optional_string("occurred_at")
    event_type = optional_string("event_type")
    unit_id = optional_string("unit_id")
    unit_name = optional_string("unit_name")
    if not raw_time:
        raise WialonParseError("missing occurred_at")
    if not event_type:
        raise WialonParseError("missing event_type")
    if not (unit_id or unit_name):
        raise WialonParseError("missing unit_id or unit_name")
    try:
        zone_name = integration.field_mapping.get("_timezone", "UTC")
        if not isinstance(zone_name, str):
            raise ValueError
        zone = ZoneInfo(zone_name)
    except ValueError, ZoneInfoNotFoundError:
        raise WialonParseError("invalid _timezone") from None
    try:
        try:
            epoch = float(raw_time.replace(",", "."))
        except ValueError:
            pattern = integration.field_mapping.get("_time_format")
            if pattern is not None and not isinstance(pattern, str):
                raise ValueError from None
            occurred_at = (
                datetime.strptime(raw_time, pattern)
                if pattern
                else datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
            )
            if occurred_at.tzinfo is None:
                occurred_at = occurred_at.replace(tzinfo=zone)
            occurred_at = occurred_at.astimezone(UTC)
        else:
            occurred_at = datetime.fromtimestamp(epoch / 1000 if epoch > 1e11 else epoch, UTC)
    except ValueError, OverflowError, OSError:
        raise WialonParseError("invalid occurred_at") from None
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
        geofence=optional_string("geofence"),
    )
