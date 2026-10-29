"""Inventario Wialon; solo referencias a secretos, sin adaptador ni credenciales."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UpdatedAt, UUIDPrimaryKey


class WialonIntegration(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "integraciones_wialon"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("id_organizacion", "nombre", name="un_integraciones_wialon_nombre"),
        CheckConstraint("referencia_secreto ~ '^[A-Z][A-Z0-9_]{2,63}$'", name="referencia_secreto"),
        CheckConstraint(
            "referencia_secreto_notificacion_web ~ '^[A-Z][A-Z0-9_]{2,63}$'",
            name="referencia_secreto_notificacion_web",
        ),
        CheckConstraint("estado IN ('active', 'paused')", name="estado"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    name: Mapped[str] = mapped_column("nombre", Text)
    base_url: Mapped[str] = mapped_column("url_base", Text)
    secret_ref: Mapped[str] = mapped_column("referencia_secreto", Text)
    webhook_secret_ref: Mapped[str] = mapped_column("referencia_secreto_notificacion_web", Text)
    field_mapping: Mapped[dict[str, object]] = mapped_column(
        "mapeo_campos", JSONB, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column("estado", Text, server_default="active")
    last_synced_at: Mapped[datetime | None] = mapped_column(
        "sincronizado_por_ultima_vez_en", DateTime(timezone=True)
    )


class WialonAccount(UUIDPrimaryKey, Base):
    __tablename__ = "cuentas_wialon"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("id_integracion", "id_externo"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_integracion"],
            ["integraciones_wialon.id_organizacion", "integraciones_wialon.id"],
            name="cf_cuentas_wialon_id_organizacion_integraciones_wialon",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"],
            ["clientes.id_organizacion", "clientes.id"],
            name="cf_cuentas_wialon_id_organizacion_clientes",
        ),
        CheckConstraint("estado IN ('observed', 'confirmed', 'ignored')", name="estado"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    integration_id: Mapped[uuid.UUID] = mapped_column("id_integracion")
    external_id: Mapped[str] = mapped_column("id_externo", Text)
    name: Mapped[str | None] = mapped_column("nombre", Text)
    status: Mapped[str] = mapped_column("estado", Text, server_default="observed")
    customer_id: Mapped[uuid.UUID | None] = mapped_column("id_cliente")
    raw: Mapped[dict[str, object]] = mapped_column(
        "datos_crudos", JSONB, server_default=text("'{}'::jsonb")
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        "visto_por_primera_vez_en", DateTime(timezone=True), server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        "visto_por_ultima_vez_en", DateTime(timezone=True), server_default=func.now()
    )


class WialonResource(UUIDPrimaryKey, Base):
    __tablename__ = "recursos_wialon"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("id_integracion", "id_externo"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_integracion"],
            ["integraciones_wialon.id_organizacion", "integraciones_wialon.id"],
            name="cf_recursos_wialon_id_organizacion_integraciones_wialon",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cuenta"],
            ["cuentas_wialon.id_organizacion", "cuentas_wialon.id"],
            name="cf_recursos_wialon_id_organizacion_cuentas_wialon",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    integration_id: Mapped[uuid.UUID] = mapped_column("id_integracion")
    account_id: Mapped[uuid.UUID | None] = mapped_column("id_cuenta")
    external_id: Mapped[str] = mapped_column("id_externo", Text)
    name: Mapped[str | None] = mapped_column("nombre", Text)
    raw: Mapped[dict[str, object]] = mapped_column(
        "datos_crudos", JSONB, server_default=text("'{}'::jsonb")
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        "visto_por_ultima_vez_en", DateTime(timezone=True), server_default=func.now()
    )


class Unit(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "unidades"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("id_integracion", "id_externo"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_integracion"],
            ["integraciones_wialon.id_organizacion", "integraciones_wialon.id"],
            name="cf_unidades_id_organizacion_integraciones_wialon",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_recurso"],
            ["recursos_wialon.id_organizacion", "recursos_wialon.id"],
            name="cf_unidades_id_organizacion_recursos_wialon",
        ),
        CheckConstraint("estado IN ('active', 'inactive')", name="estado"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    integration_id: Mapped[uuid.UUID] = mapped_column("id_integracion")
    resource_id: Mapped[uuid.UUID | None] = mapped_column("id_recurso")
    external_id: Mapped[str] = mapped_column("id_externo", Text)
    name: Mapped[str] = mapped_column("nombre", Text)
    alias: Mapped[str | None] = mapped_column("alias", Text)
    plate: Mapped[str | None] = mapped_column("placa", Text)
    status: Mapped[str] = mapped_column("estado", Text, server_default="active")
    raw: Mapped[dict[str, object]] = mapped_column(
        "datos_crudos", JSONB, server_default=text("'{}'::jsonb")
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(
        "visto_por_ultima_vez_en", DateTime(timezone=True)
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(
        "sincronizado_por_ultima_vez_en", DateTime(timezone=True)
    )


Index("idx_unidades_organizacion_nombre", Unit.tenant_id, func.lower(Unit.name))
