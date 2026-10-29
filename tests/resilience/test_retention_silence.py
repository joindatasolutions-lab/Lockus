"""Barridos con tiempo controlado."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from lockus.core.config import Settings
from lockus.db.engine import get_engine
from lockus.db.models.capture import WialonRawPayload
from lockus.db.models.core import AuditLog
from lockus.db.models.wialon import WialonIntegration
from lockus.ops.retention import purge
from lockus.ops.silence import check_silence
from tests.support.factories import make_tenant


def test_silence_and_retention(clean_db: str) -> None:
    now = datetime.now(UTC)
    settings = Settings(_env_file=None)
    with Session(get_engine()) as db:
        tenant = make_tenant(db)
        integration = WialonIntegration(
            tenant_id=tenant.id,
            name="test",
            base_url="https://test.invalid",
            secret_ref="TEST_SECRET",
            webhook_secret_ref="TEST_SECRET",
            created_at=now - timedelta(hours=2),
        )
        db.add(integration)
        db.flush()
        db.add(
            WialonRawPayload(
                tenant_id=tenant.id,
                integration_id=integration.id,
                kind="push",
                sha256="0" * 64,
                size_bytes=1,
                payload={},
                received_at=now - timedelta(days=settings.RETENTION_RAW_DAYS + 1),
            )
        )
        db.flush()
        assert check_silence(db, settings, now) == 1
        assert check_silence(db, settings, now) == 0
        db.flush()
        count = db.scalar(select(func.count()).select_from(AuditLog))
        db.execute(
            text(
                "CREATE TABLE eventos_gps_2000_01 PARTITION OF eventos_gps "
                "FOR VALUES FROM ('2000-01-01') TO ('2000-02-01')"
            )
        )
        result = purge(db, settings, now)
        assert result["raw"] == 1
        assert result["partitions"] >= 1
        assert db.scalar(text("SELECT to_regclass('eventos_gps_2000_01')")) is None
        assert db.scalar(select(func.count()).select_from(AuditLog)) == count
        db.rollback()
