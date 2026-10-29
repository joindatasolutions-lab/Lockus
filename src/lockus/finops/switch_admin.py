"""Switch administration with immutable audit trail."""

from uuid import UUID

from sqlalchemy.orm import Session

from lockus.db.models.core import AuditLog, SystemSetting


def set_switch(db: Session, enabled: bool, reason: str, actor_id: UUID) -> None:
    row = db.get(SystemSetting, "kill_switch", with_for_update=True)
    if row is None:
        row = SystemSetting(key="kill_switch", value=enabled, updated_by=actor_id)
        db.add(row)
    else:
        row.value = enabled
        row.updated_by = actor_id
    db.add(
        AuditLog(
            actor_user_id=actor_id,
            actor_role="super_admin",
            action="kill_switch.changed",
            detail={"enabled": enabled, "reason": reason},
        )
    )
    db.flush()
