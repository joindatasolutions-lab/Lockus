"""Colas persistentes; atributos Python en ingles, identificadores SQL en espanol."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UUIDPrimaryKey


class QueueFields(UUIDPrimaryKey):
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    dedupe_key: Mapped[str] = mapped_column("clave_deduplicacion", Text)
    payload: Mapped[dict[str, object]] = mapped_column("contenido", JSONB)
    status: Mapped[str] = mapped_column("estado", Text, server_default="pending")
    attempts: Mapped[int] = mapped_column("intentos", server_default=text("0"))
    available_at: Mapped[datetime] = mapped_column(
        "disponible_en", DateTime(timezone=True), server_default=func.now()
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        "bloqueado_hasta", DateTime(timezone=True)
    )
    processed_at: Mapped[datetime | None] = mapped_column("procesado_en", DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column("ultimo_error", Text)


class InboxEvent(QueueFields, Base):
    __tablename__ = "eventos_entrada"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "clave_deduplicacion"),
        UniqueConstraint("id_organizacion", "id", name="un_eventos_entrada_organizacion_id"),
        CheckConstraint("origen IN ('wialon', 'meta', 'replay')", name="origen"),
        CheckConstraint(
            "estado IN ('pending', 'processing', 'processed', 'ignored', 'failed', 'dead')",
            name="estado",
        ),
        Index(
            "idx_eventos_entrada_reclamo",
            "disponible_en",
            postgresql_where=text("estado IN ('pending', 'processing')"),
        ),
    )

    source: Mapped[str] = mapped_column("origen", Text)
    integration_id: Mapped[uuid.UUID | None] = mapped_column("id_integracion")
    headers: Mapped[dict[str, object]] = mapped_column(
        "cabeceras", JSONB, server_default=text("'{}'::jsonb")
    )
    received_at: Mapped[datetime] = mapped_column(
        "recibido_en", DateTime(timezone=True), server_default=func.now()
    )
    test_run_id: Mapped[uuid.UUID | None] = mapped_column("id_ejecucion_prueba")


class OutboxEvent(QueueFields, CreatedAt, Base):
    __tablename__ = "eventos_salida"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "clave_deduplicacion"),
        UniqueConstraint("id_organizacion", "id", name="un_eventos_salida_organizacion_id"),
        CheckConstraint("tipo IN ('send_message', 'notify_admin')", name="tipo"),
        CheckConstraint(
            "estado IN ('pending', 'processing', 'done', 'ignored', 'failed', 'dead')",
            name="estado",
        ),
        Index(
            "idx_eventos_salida_reclamo",
            "disponible_en",
            postgresql_where=text("estado IN ('pending', 'processing')"),
        ),
    )

    kind: Mapped[str] = mapped_column("tipo", Text)
