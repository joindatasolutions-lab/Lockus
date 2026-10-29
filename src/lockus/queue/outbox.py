"""Reintentos y DLQ; la publicacion ocurre despues de cerrar la transaccion."""

import json
import random
from datetime import timedelta

from sqlalchemy import func

from lockus.core.config import Settings, get_settings
from lockus.db.session import session_scope
from lockus.queue.backoff import next_delay
from lockus.queue.claim import QueueEvent, owned_update
from lockus.queue.pubsub import Publisher


def fail(
    row: QueueEvent,
    error: str,
    *,
    publisher: Publisher,
    rng: random.Random | None = None,
    settings: Settings | None = None,
) -> bool:
    """Error es un codigo estable, nunca el texto crudo de una excepcion externa.

    Solo el propietario vigente puede fallar un evento. Repetir fail sobre un
    reclamo ya finalizado no publica una segunda notificacion DLQ.
    La fila dead se confirma antes de publicar: una interrupcion entre ambos
    pasos conserva la fila, pero puede dejarla sin notificacion DLQ.
    """
    config = settings or get_settings()
    dead = row.attempts >= config.OUTBOX_MAX_ATTEMPTS
    delay = 0.0 if dead else next_delay(row.attempts, rng=rng, settings=config)
    with session_scope() as session:
        changed = session.scalar(
            owned_update(row)
            .values(
                status="dead" if dead else "pending",
                locked_until=None,
                available_at=func.now() + timedelta(seconds=delay),
                last_error=error,
            )
            .returning(type(row).id)
        )
    if changed is None:
        return False
    if dead:
        publisher.publish(
            config.PUBSUB_TOPIC_DLQ,
            json.dumps({"id": str(row.id), "tenant_id": str(row.tenant_id)}).encode(),
            {"queue": "inbox" if row.__tablename__ == "eventos_entrada" else "outbox"},
        )
    return True
