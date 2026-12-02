"""Procesamiento de eventos Wialon."""

import base64
import uuid

from sqlalchemy import func, select

from lockus.core.config import get_settings
from lockus.db.models.events import GpsEvent
from lockus.db.models.queue import InboxEvent
from lockus.db.models.wialon import Unit, WialonIntegration
from lockus.db.session import session_scope
from lockus.messaging.inbound import process_meta
from lockus.queue.claim import QueueEvent, owned_update
from lockus.queue.inbox import HANDLERS
from lockus.queue.pubsub import get_publisher
from lockus.rules.engine import evaluate_rules
from lockus.rules.ingest import parse_wialon_push
from lockus.services.app_factory import create_app


def process_wialon(row: QueueEvent) -> None:
    if not isinstance(row, InboxEvent) or row.integration_id is None:
        raise ValueError("Invalid Wialon inbox")
    pending = 0
    with session_scope() as session:
        owned = session.scalar(
            select(InboxEvent)
            .where(
                InboxEvent.id == row.id,
                InboxEvent.tenant_id == row.tenant_id,
                InboxEvent.status == "processing",
                InboxEvent.attempts == row.attempts,
                InboxEvent.locked_until == row.locked_until,
                InboxEvent.locked_until >= func.now(),
            )
            .with_for_update()
        )
        if owned is None:
            return
        integration = session.scalar(
            select(WialonIntegration).where(
                WialonIntegration.tenant_id == row.tenant_id,
                WialonIntegration.id == row.integration_id,
            )
        )
        if integration is None:
            raise ValueError("Missing integration")
        body = row.payload.get("body_base64")
        content_type = row.payload.get("content_type")
        method = row.payload.get("method", "POST")
        params = row.payload.get("query", {})
        if (
            not isinstance(body, str)
            or not isinstance(content_type, str)
            or not isinstance(method, str)
            or not isinstance(params, dict)
            or not all(isinstance(k, str) and isinstance(v, str) for k, v in params.items())
        ):
            raise ValueError("Invalid inbox payload")
        canonical = parse_wialon_push(
            integration, method, params, base64.b64decode(body, validate=True), content_type
        )
        query = select(Unit).where(
            Unit.tenant_id == row.tenant_id, Unit.integration_id == row.integration_id
        )
        if canonical.unit_id is not None:
            query = query.where(Unit.external_id == canonical.unit_id)
        else:
            query = query.where(Unit.name == canonical.unit_name)
        matches = list(session.scalars(query.limit(2)))
        if len(matches) != 1:
            session.execute(
                owned_update(row).values(
                    status="ignored",
                    locked_until=None,
                    processed_at=func.now(),
                    last_error="unknown_unit",
                )
            )
            return
        existing = session.scalar(
            select(GpsEvent).where(
                GpsEvent.tenant_id == row.tenant_id, GpsEvent.inbox_event_id == row.id
            )
        )
        if existing is None and canonical.event_id is not None and row.test_run_id is None:
            existing = session.scalar(
                select(GpsEvent).where(
                    GpsEvent.tenant_id == row.tenant_id,
                    GpsEvent.integration_id == row.integration_id,
                    GpsEvent.external_event_id == canonical.event_id,
                    GpsEvent.occurred_at == canonical.occurred_at,
                )
            )
        if existing is None:
            raw_id = row.payload.get("raw_payload_id")
            existing = GpsEvent(
                tenant_id=row.tenant_id,
                integration_id=row.integration_id,
                unit_id=matches[0].id,
                event_type=canonical.event_type,
                occurred_at=canonical.occurred_at,
                lat=canonical.lat,
                lon=canonical.lon,
                speed_kmh=canonical.speed_kmh,
                address=canonical.address,
                geofence=canonical.geofence,
                external_event_id=canonical.event_id if row.test_run_id is None else None,
                inbox_event_id=row.id,
                raw_payload_id=uuid.UUID(raw_id) if isinstance(raw_id, str) else None,
            )
            session.add(existing)
            session.flush()
        pending = evaluate_rules(session, existing, test_run_id=row.test_run_id)
    if pending:
        get_publisher().publish(get_settings().PUBSUB_TOPIC_OUTBOUND, str(row.id).encode(), {})


HANDLERS["wialon"] = process_wialon
HANDLERS["replay"] = process_wialon
HANDLERS["meta"] = process_meta
app = create_app("event-worker")
