"""Detecta periodos de silencio por integracion."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.core.config import Settings
from lockus.db.models.core import AuditLog, SystemSetting
from lockus.db.models.queue import InboxEvent
from lockus.db.models.wialon import WialonIntegration


def check_silence(db: Session, settings: Settings, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    cutoff = now - timedelta(minutes=settings.SILENCE_ALERT_MINUTES)
    db.execute(
        insert(SystemSetting).values(key="silence_alerts", value={}).on_conflict_do_nothing()
    )
    setting = db.get(SystemSetting, "silence_alerts", with_for_update=True)
    assert setting is not None
    alerts = dict(setting.value) if isinstance(setting.value, dict) else {}
    count = 0
    for integration in db.scalars(
        select(WialonIntegration).where(WialonIntegration.status == "active")
    ):
        latest = db.scalar(
            select(func.max(InboxEvent.received_at)).where(
                InboxEvent.integration_id == integration.id,
                InboxEvent.tenant_id == integration.tenant_id,
            )
        )
        key = str(integration.id)
        if (latest or integration.created_at) > cutoff:
            alerts.pop(key, None)
            continue
        previous = alerts.get(key)
        if isinstance(previous, str) and datetime.fromisoformat(previous) > cutoff:
            continue
        alerts[key] = now.isoformat()
        db.add(
            AuditLog(
                tenant_id=integration.tenant_id,
                action="integration.silent",
                entity_type="integration",
                entity_id=key,
            )
        )
        count += 1
    setting.value = alerts
    return count
