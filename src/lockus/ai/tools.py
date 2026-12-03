"""Read-only tools and separately committed audit records."""

import time
import uuid
from datetime import UTC, datetime

from sqlalchemy import select, text

from lockus.ai.authorize import authorize_unit_access
from lockus.ai.hardware_tool import execute_hardware
from lockus.ai.help_tool import execute_help
from lockus.core.config import get_settings
from lockus.db.models.ai import AIToolExecution
from lockus.db.models.customers import Contact
from lockus.db.models.events import GpsEvent
from lockus.db.models.whatsapp_access import WhatsAppSession
from lockus.db.models.wialon import Unit
from lockus.db.session import session_scope
from lockus.domain.clients.consents import chat_decision


def _resolve_unit(aliases: dict[str, Unit], ref: object) -> Unit | None:
    """Resuelve SOLO dentro del conjunto autorizado: por referencia (U1) o por nombre unico."""
    if not isinstance(ref, str) or not ref.strip():
        return None
    key = ref.strip().lower()
    by_ref = {name.lower(): unit for name, unit in aliases.items()}
    if key in by_ref:
        return by_ref[key]
    matches = [u for u in aliases.values() if key in {u.name.lower(), (u.alias or "").lower()}]
    return matches[0] if len(matches) == 1 else None


def execute_tool(
    tenant_id: uuid.UUID,
    contact_id: uuid.UUID,
    run_id: uuid.UUID,
    name: str,
    args: dict[str, object],
    *,
    execute: bool = True,
    access_id: uuid.UUID | None = None,
) -> dict[str, object]:
    if name == "buscar_ayuda":
        return execute_help(tenant_id, run_id, args, execute=execute)
    if name == "buscar_hardware":
        return execute_hardware(tenant_id, run_id, args, execute=execute)
    start = time.monotonic()
    authorized = False
    result: dict[str, object] = {"error": "not_authorized"}
    try:
        with session_scope() as session:
            session.execute(text("SET TRANSACTION READ ONLY"))
            contact = session.scalar(
                select(Contact).where(Contact.tenant_id == tenant_id, Contact.id == contact_id)
            )
            now = datetime.now(UTC)
            access = (
                session.scalar(
                    select(WhatsAppSession).where(
                        WhatsAppSession.id == access_id,
                        WhatsAppSession.tenant_id == tenant_id,
                        WhatsAppSession.contact_id == contact_id,
                        WhatsAppSession.revoked_at.is_(None),
                        WhatsAppSession.started_at <= now,
                        WhatsAppSession.expires_at > now,
                    )
                )
                if access_id is not None
                else None
            )
            if contact is not None and execute and (access_id is None or access is not None):
                query = select(Unit).where(Unit.tenant_id == tenant_id).order_by(Unit.id)
                wialon = access is not None and access.method == "wialon"
                if access is not None and wialon:
                    query = query.where(Unit.external_id.in_(access.visible_wialon_units or []))
                units = session.scalars(query).all()
                allowed = [
                    u
                    for u in units
                    if authorize_unit_access(session, contact, u, now=now, access=access)
                ]
                aliases = {f"U{i}": unit for i, unit in enumerate(allowed, 1)}
                if name == "list_my_units":
                    consent = chat_decision(
                        session,
                        tenant_id,
                        contact_id,
                        access.phone_e164 if access is not None else contact.phone_e164,
                        now,
                    )
                    authorized = consent == "opt_in" and (
                        contact.status == "active"
                        or (
                            wialon
                            and access is not None
                            and access.phone_e164 == contact.phone_e164
                        )
                    )
                    if authorized:
                        result = {
                            "units": [
                                {"unit_ref": ref, "name": unit.alias or unit.name}
                                for ref, unit in aliases.items()
                            ],
                            "data_age_seconds": 0,
                            "stale": False,
                        }
                        if wialon and not aliases:
                            result["notice"] = "Tu usuario de Wialon no tiene unidades visibles."
                else:
                    ref = args.get("unit_ref")
                    unit = _resolve_unit(aliases, ref)
                    if unit is not None and name in {
                        "get_unit_status",
                        "get_last_position",
                        "get_recent_events",
                    }:
                        authorized = True
                        limit = args.get("limit", 10)
                        limit = min(10, max(1, limit)) if isinstance(limit, int) else 10
                        events = session.scalars(
                            select(GpsEvent)
                            .where(GpsEvent.tenant_id == tenant_id, GpsEvent.unit_id == unit.id)
                            .order_by(GpsEvent.occurred_at.desc())
                            .limit(limit if name == "get_recent_events" else 1)
                        ).all()
                        now = datetime.now(UTC)
                        age = (
                            max(0, int((now - events[0].occurred_at).total_seconds()))
                            if events
                            else None
                        )
                        result = {
                            "unit_ref": ref,
                            "data_age_seconds": age,
                            "stale": age is not None
                            and age > get_settings().AI_STALE_NOTICE_SECONDS,
                        }
                        if result["stale"] and age is not None:
                            result["notice"] = f"Dato con antigüedad de {age // 60} min."
                        data = [
                            {
                                "occurred_at": e.occurred_at.isoformat(),
                                "event_type": e.event_type,
                                "lat": str(e.lat) if e.lat is not None else None,
                                "lon": str(e.lon) if e.lon is not None else None,
                                "address": e.address,
                                "geofence": e.geofence,
                                "speed_kmh": str(e.speed_kmh) if e.speed_kmh is not None else None,
                            }
                            for e in events
                        ]
                        result["events" if name == "get_recent_events" else "data"] = (
                            data if name == "get_recent_events" else (data[0] if data else None)
                        )
    finally:
        with session_scope() as audit:
            audit.add(
                AIToolExecution(
                    tenant_id=tenant_id,
                    run_id=run_id,
                    tool_name=name,
                    authorized=authorized,
                    args=args,
                    result_summary="authorized" if authorized else "not_authorized",
                    duration_ms=int((time.monotonic() - start) * 1000),
                )
            )
    return result
