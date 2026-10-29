"""Redacted Wialon captures and test mode records."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UUIDPrimaryKey


class WialonRawPayload(UUIDPrimaryKey, Base):
    __tablename__ = "cargas_crudas_wialon"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_integracion"],
            ["integraciones_wialon.id_organizacion", "integraciones_wialon.id"],
            name="cf_cargas_crudas_wialon_id_organizacion_integraciones_wialon",
            ondelete="CASCADE",
        ),
        CheckConstraint("tipo IN ('discovery', 'push', 'event')", name="tipo"),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    integration_id: Mapped[uuid.UUID] = mapped_column("id_integracion")
    kind: Mapped[str] = mapped_column("tipo", Text)
    content_type: Mapped[str | None] = mapped_column("tipo_contenido", Text)
    sha256: Mapped[str] = mapped_column("huella_sha256", Text)
    size_bytes: Mapped[int] = mapped_column("tamano_bytes", Integer)
    payload: Mapped[dict[str, object]] = mapped_column("contenido", JSONB)
    received_at: Mapped[datetime] = mapped_column(
        "recibido_en", DateTime(timezone=True), server_default=func.now()
    )


Index(
    "idx_cargas_crudas_wialon_integracion_recepcion",
    WialonRawPayload.tenant_id,
    WialonRawPayload.integration_id,
    WialonRawPayload.received_at.desc(),
)


class TestNumber(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "numeros_prueba"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("id_organizacion", "telefono_e164", name="un_numeros_prueba_telefono"),
        CheckConstraint("telefono_e164 ~ '^\\+[1-9][0-9]{7,14}$'", name="telefono_e164"),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    phone_e164: Mapped[str] = mapped_column("telefono_e164", Text)
    label: Mapped[str | None] = mapped_column("etiqueta", Text)
    is_active: Mapped[bool] = mapped_column("activo", Boolean, server_default=text("true"))
    created_by: Mapped[uuid.UUID | None] = mapped_column("creado_por", ForeignKey("usuarios.id"))


class TestRun(UUIDPrimaryKey, Base):
    __tablename__ = "ejecuciones_prueba"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        CheckConstraint("tipo IN ('replay', 'simulate_inbound', 'manual')", name="tipo"),
        CheckConstraint("estado IN ('running', 'completed', 'failed')", name="estado"),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    kind: Mapped[str] = mapped_column("tipo", Text)
    status: Mapped[str] = mapped_column("estado", Text, server_default="running")
    started_by: Mapped[uuid.UUID | None] = mapped_column("iniciado_por", ForeignKey("usuarios.id"))
    started_at: Mapped[datetime] = mapped_column(
        "iniciado_en", DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column("finalizado_en", DateTime(timezone=True))
    summary: Mapped[dict[str, object]] = mapped_column(
        "resumen", JSONB, server_default=text("'{}'::jsonb")
    )
