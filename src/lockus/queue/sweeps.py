"""Registro extensible y recuperacion de leases vencidos."""

import importlib
import pkgutil
from collections.abc import Callable

from sqlalchemy import func, select, update

import lockus
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.db.session import session_scope

type Sweep = Callable[[], dict[str, int]]
SWEEPS: dict[str, Sweep] = {}


def sweep(name: str) -> Callable[[Sweep], Sweep]:
    def register(function: Sweep) -> Sweep:
        if name in SWEEPS and SWEEPS[name] is not function:
            raise ValueError(f"Duplicate sweep: {name}")
        SWEEPS[name] = function
        return function

    return register


def load_all() -> None:
    for module in pkgutil.walk_packages(lockus.__path__, lockus.__name__ + "."):
        if module.name.endswith(".sweeps"):
            importlib.import_module(module.name)


def requeue_stale(table: type[InboxEvent] | type[OutboxEvent]) -> dict[str, int]:
    with session_scope() as session:
        expired = (
            select(table.id)
            .where(table.status == "processing", table.locked_until < func.now())
            .with_for_update(skip_locked=True)
        )
        ids = list(
            session.scalars(
                update(table)
                .where(table.id.in_(expired))
                .values(status="pending", locked_until=None, available_at=func.now())
                .returning(table.id)
            )
        )
    return {"requeued": len(ids)}


@sweep("requeue-stale-inbox")
def requeue_stale_inbox() -> dict[str, int]:
    return requeue_stale(InboxEvent)


@sweep("requeue-stale-outbox")
def requeue_stale_outbox() -> dict[str, int]:
    return requeue_stale(OutboxEvent)
