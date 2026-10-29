"""AI run and immutable tool audit records."""

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UUIDPrimaryKey


class AIRun(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "ejecuciones_ia"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_conversacion"],
            ["conversaciones.id_organizacion", "conversaciones.id"],
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"], ["clientes.id_organizacion", "clientes.id"]
        ),
        CheckConstraint("estado IN ('ok', 'handoff', 'blocked_by_budget', 'error')", name="estado"),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    conversation_id: Mapped[uuid.UUID] = mapped_column("id_conversacion")
    customer_id: Mapped[uuid.UUID | None] = mapped_column("id_cliente")
    model: Mapped[str] = mapped_column("modelo", Text)
    tokens_in: Mapped[int] = mapped_column("tokens_entrada", Integer, default=0)
    tokens_cached: Mapped[int] = mapped_column("tokens_cache", Integer, default=0)
    tokens_out: Mapped[int] = mapped_column("tokens_salida", Integer, default=0)
    latency_ms: Mapped[int] = mapped_column("latencia_ms", Integer, default=0)
    status: Mapped[str] = mapped_column("estado", Text)


class AIToolExecution(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "ejecuciones_herramientas_ia"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_ejecucion_ia"],
            ["ejecuciones_ia.id_organizacion", "ejecuciones_ia.id"],
        ),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    run_id: Mapped[uuid.UUID] = mapped_column("id_ejecucion_ia")
    tool_name: Mapped[str] = mapped_column("nombre_herramienta", Text)
    authorized: Mapped[bool] = mapped_column("autorizado", Boolean)
    args: Mapped[dict[str, object]] = mapped_column("argumentos", JSONB)
    result_summary: Mapped[str] = mapped_column("resumen_resultado", Text)
    duration_ms: Mapped[int] = mapped_column("duracion_ms", Integer)
