"""Scheduled FinOps aggregation."""

from lockus.db.session import session_scope
from lockus.finops.rollups import rollup_usage
from lockus.queue.sweeps import sweep


@sweep("rollup-usage")
def sweep_usage() -> dict[str, int]:
    with session_scope() as session:
        return {"rolled_up": rollup_usage(session)}
