"""Insercion idempotente y consumo acotado de ambas colas."""

import uuid
from collections.abc import Callable

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.core.config import get_settings
from lockus.core.problems import WialonParseError
from lockus.db.models.queue import InboxEvent, OutboxEvent
from lockus.db.session import session_scope
from lockus.queue.claim import QueueEvent, claim_batch, owned_update
from lockus.queue.outbox import fail
from lockus.queue.pubsub import Publisher

HANDLERS: dict[str, Callable[[QueueEvent], None]] = {}


def enqueue[Event: QueueEvent](
    session: Session,
    table: type[Event],
    *,
    tenant_id: uuid.UUID,
    dedupe_key: str,
    payload: dict[str, object],
    **fields: object,
) -> uuid.UUID:
    """Participa en la transaccion del llamador; no publica antes del commit.

    El dominio comprueba consentimiento antes de solicitar eventos send_message.
    Esta capa persiste eventos genericos y no consulta reglas de negocio.
    """
    if table not in (InboxEvent, OutboxEvent):
        raise ValueError("Invalid queue table")
    values = {**fields, "tenant_id": tenant_id, "dedupe_key": dedupe_key, "payload": payload}
    statement = (
        insert(table)
        .values(**values)
        .on_conflict_do_nothing(index_elements=[table.tenant_id, table.dedupe_key])
        .returning(table.id)
    )
    inserted = session.scalar(statement)
    if inserted is not None:
        return inserted
    existing = session.scalar(
        select(table.id).where(table.tenant_id == tenant_id, table.dedupe_key == dedupe_key)
    )
    if existing is None:
        raise RuntimeError("Queue dedupe row disappeared")
    return existing


def drain_batch[Event: QueueEvent](
    table: type[Event], publisher: Publisher, limit: int = 100
) -> int:
    """Un lote por peticion; ninguna sesion permanece abierta durante un handler."""
    with session_scope() as session:
        rows = claim_batch(session, table, limit, get_settings().OUTBOX_LEASE_SECONDS)
        session.flush()
        session.expunge_all()
    for row in rows:
        key = row.source if isinstance(row, InboxEvent) else row.kind
        handler = HANDLERS.get(key)
        try:
            if handler is not None:
                handler(row)
        except WialonParseError as exc:
            fail(row, str(exc), publisher=publisher)
            continue
        except Exception:
            # No almacenar excepciones de proveedores: pueden contener secretos o cuerpos.
            fail(row, "handler_failed", publisher=publisher)
            continue
        status = (
            "ignored"
            if handler is None
            else ("processed" if isinstance(row, InboxEvent) else "done")
        )
        with session_scope() as session:
            values: dict[str, object] = {}
            if isinstance(row, InboxEvent) and row.source == "meta":
                values["payload"] = {"kind": row.payload.get("kind"), "item": "***"}
            session.execute(
                owned_update(row).values(
                    status=status,
                    locked_until=None,
                    processed_at=func.now(),
                    last_error=None,
                    **values,
                )
            )
    return len(rows)
