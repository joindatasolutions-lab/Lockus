"""Mark discovered inventory as synchronized."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.orm import Session

from lockus.db.models.wialon import Unit, WialonIntegration


def sync_units(session: Session, integration_id: UUID) -> None:
    now = datetime.now(UTC)
    session.execute(
        update(Unit).where(Unit.integration_id == integration_id).values(last_synced_at=now)
    )
    session.execute(
        update(WialonIntegration)
        .where(WialonIntegration.id == integration_id)
        .values(last_synced_at=now)
    )
