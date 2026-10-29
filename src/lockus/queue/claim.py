"""Reclamos atomicos y actualizaciones protegidas por el intento y el lease."""

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session
from sqlalchemy.sql.dml import Update

from lockus.db.models.queue import InboxEvent, OutboxEvent

type QueueEvent = InboxEvent | OutboxEvent


def claim_batch[Event: QueueEvent](
    session: Session, table: type[Event], limit: int, lease_seconds: int
) -> list[Event]:
    """El llamador confirma y cierra la sesion antes de cualquier llamada de red."""
    if table not in (InboxEvent, OutboxEvent) or limit < 1 or lease_seconds < 1:
        raise ValueError("Invalid queue claim")
    # El identificador procede exclusivamente de los dos modelos admitidos.
    statement = text(f"""
        UPDATE {table.__tablename__}
        SET estado = 'processing',
            bloqueado_hasta = now() + :lease * interval '1 second',
            intentos = intentos + 1
        WHERE id IN (
            SELECT id FROM {table.__tablename__}
            WHERE (estado = 'pending' AND disponible_en <= now())
               OR (estado = 'processing' AND bloqueado_hasta < now())
            ORDER BY disponible_en, id
            FOR UPDATE SKIP LOCKED LIMIT :n
        ) RETURNING *
    """)
    return list(
        session.scalars(
            select(table).from_statement(statement).execution_options(populate_existing=True),
            {"lease": lease_seconds, "n": limit},
        )
    )


def owned_update(row: QueueEvent) -> Update:
    """Un intento anterior o un lease vencido no puede finalizar un reclamo nuevo."""
    model = type(row)
    return update(model).where(
        model.id == row.id,
        model.tenant_id == row.tenant_id,
        model.status == "processing",
        model.attempts == row.attempts,
        model.locked_until == row.locked_until,
        model.locked_until >= text("now()"),
    )
