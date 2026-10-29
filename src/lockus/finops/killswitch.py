"""Global messaging pause backed by system settings."""

from sqlalchemy.orm import Session

from lockus.db.models.core import SystemSetting


def kill_switch_active(session: Session) -> bool:
    """A missing switch is off; only an explicit JSON true enables it."""
    setting = session.get(SystemSetting, "kill_switch")
    return setting is not None and setting.value is True
