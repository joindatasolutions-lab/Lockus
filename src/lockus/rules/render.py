"""Fuentes de parametros permitidas para las plantillas."""

from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo


def render_parameters(
    bindings: list[str],
    *,
    unit_name: str,
    event_type: str,
    occurred_at: datetime,
    address: str | None,
    speed_kmh: Decimal | None,
    customer_name: str,
) -> list[str]:
    values = {
        "unit.name": unit_name,
        "event.type": event_type,
        "event.occurred_at": occurred_at.astimezone(ZoneInfo("America/Mexico_City")).strftime(
            "%d/%m/%Y %H:%M"
        ),
        "event.address": address or "",
        "event.speed_kmh": "" if speed_kmh is None else str(speed_kmh),
        "customer.name": customer_name,
    }
    return [values[binding] for binding in bindings]
