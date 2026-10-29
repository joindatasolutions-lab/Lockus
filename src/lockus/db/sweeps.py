"""Barridos del esquema."""

from lockus.db.partitions import ensure_partitions
from lockus.db.session import session_scope
from lockus.queue.sweeps import sweep


@sweep("ensure-partitions")
def sweep_partitions() -> dict[str, int]:
    with session_scope() as session:
        count = ensure_partitions(session)
    return {"checked": count}
