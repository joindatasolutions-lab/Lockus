"""Registro de barridos operativos."""

from lockus.core.config import get_settings
from lockus.db.session import session_scope
from lockus.ops.retention import purge
from lockus.ops.silence import check_silence
from lockus.queue.sweeps import sweep


@sweep("silence-check")
def silence_check() -> dict[str, int]:
    with session_scope() as db:
        return {"alerts": check_silence(db, get_settings())}


@sweep("retention")
def retention() -> dict[str, int]:
    with session_scope() as db:
        return purge(db, get_settings())
