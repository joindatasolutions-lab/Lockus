"""FinOps storage; physical identifiers follow the Spanish schema glossary."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UpdatedAt, UUIDPrimaryKey


class RateCard(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "tarifas"
    __table_args__ = (
        CheckConstraint("proveedor IN ('meta_whatsapp', 'openai', 'gcp')", name="proveedor"),
        CheckConstraint("unidad IN ('message', '1m_tokens')", name="unidad"),
        CheckConstraint(
            "componente IN ('default', 'input', 'cached_input', 'output')", name="componente"
        ),
        CheckConstraint("estado IN ('official', 'pending_official_rate')", name="estado"),
        CheckConstraint("(estado = 'official') = (precio_usd IS NOT NULL)", name="precio_estado"),
        CheckConstraint("precio_usd IS NULL OR precio_usd >= 0", name="precio"),
        CheckConstraint("vigente_hasta IS NULL OR vigente_hasta > vigente_desde", name="vigencia"),
        UniqueConstraint(
            "proveedor", "clave", "pais", "componente", "vigente_desde", name="un_tarifas_version"
        ),
    )
    provider: Mapped[str] = mapped_column("proveedor", Text)
    key: Mapped[str] = mapped_column("clave", Text)
    country: Mapped[str] = mapped_column("pais", Text, server_default="*")
    unit: Mapped[str] = mapped_column("unidad", Text)
    component: Mapped[str] = mapped_column("componente", Text, server_default="default")
    price_usd: Mapped[Decimal | None] = mapped_column("precio_usd", Numeric(14, 6))
    status: Mapped[str] = mapped_column("estado", Text)
    effective_from: Mapped[date] = mapped_column("vigente_desde", Date)
    effective_to: Mapped[date | None] = mapped_column("vigente_hasta", Date)
    source_url: Mapped[str] = mapped_column("url_fuente", Text)
    verified_at: Mapped[date] = mapped_column("verificado_en", Date)
    created_by: Mapped[uuid.UUID | None] = mapped_column("creado_por", ForeignKey("usuarios.id"))


class UsageEvent(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "eventos_consumo"
    __table_args__ = (
        UniqueConstraint("tipo_origen", "id_origen", name="un_eventos_consumo_origen"),
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"], ["clientes.id_organizacion", "clientes.id"]
        ),
        CheckConstraint("tipo IN ('whatsapp_message', 'openai_call')", name="tipo"),
        CheckConstraint("funcion IN ('alert', 'agent_reply', 'agent_ai', 'test')", name="funcion"),
        CheckConstraint(
            "direccion IS NULL OR direccion IN ('outbound', 'inbound')", name="direccion"
        ),
        CheckConstraint(
            "estado_costo IN ('estimated', 'pending_official_rate', 'not_billable')",
            name="estado_costo",
        ),
        CheckConstraint("tipo_origen IN ('outbound_message', 'ai_run')", name="tipo_origen"),
        Index("idx_eventos_consumo_cliente_fecha", "id_organizacion", "id_cliente", "ocurrido_en"),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    customer_id: Mapped[uuid.UUID | None] = mapped_column("id_cliente")
    occurred_at: Mapped[datetime] = mapped_column("ocurrido_en", DateTime(timezone=True))
    kind: Mapped[str] = mapped_column("tipo", Text)
    feature: Mapped[str] = mapped_column("funcion", Text)
    category: Mapped[str | None] = mapped_column("categoria", Text)
    direction: Mapped[str | None] = mapped_column("direccion", Text)
    country: Mapped[str | None] = mapped_column("pais", Text)
    model: Mapped[str | None] = mapped_column("modelo", Text)
    tokens_in: Mapped[int | None] = mapped_column("tokens_entrada", BigInteger)
    tokens_cached: Mapped[int | None] = mapped_column("tokens_cache", BigInteger)
    tokens_out: Mapped[int | None] = mapped_column("tokens_salida", BigInteger)
    quantity: Mapped[Decimal] = mapped_column("cantidad", Numeric(14, 3), server_default="1")
    cost_estimated_usd: Mapped[Decimal | None] = mapped_column("costo_estimado_usd", Numeric(14, 6))
    cost_status: Mapped[str] = mapped_column("estado_costo", Text)
    rate_card_ids: Mapped[list[uuid.UUID]] = mapped_column(
        "ids_tarifas", ARRAY(UUID(as_uuid=True)), server_default=text("'{}'::uuid[]")
    )
    source_type: Mapped[str] = mapped_column("tipo_origen", Text)
    source_id: Mapped[uuid.UUID] = mapped_column("id_origen")
    test_run_id: Mapped[uuid.UUID | None] = mapped_column("id_ejecucion_prueba")


class UsageDailyRollup(UUIDPrimaryKey, Base):
    __tablename__ = "resumenes_consumo_diario"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"], ["clientes.id_organizacion", "clientes.id"]
        ),
        Index(
            "un_resumenes_consumo_diario_clave",
            "id_organizacion",
            text("coalesce(id_cliente, '00000000-0000-0000-0000-000000000000'::uuid)"),
            "fecha_consumo",
            "tipo",
            "categoria",
            "direccion",
            unique=True,
        ),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    customer_id: Mapped[uuid.UUID | None] = mapped_column("id_cliente")
    usage_date: Mapped[date] = mapped_column("fecha_consumo", Date)
    kind: Mapped[str] = mapped_column("tipo", Text)
    category: Mapped[str] = mapped_column("categoria", Text, server_default="")
    direction: Mapped[str] = mapped_column("direccion", Text, server_default="")
    quantity: Mapped[Decimal] = mapped_column("cantidad", Numeric(14, 3))
    cost_estimated_usd: Mapped[Decimal | None] = mapped_column("costo_estimado_usd", Numeric(14, 6))
    pending_quantity: Mapped[Decimal] = mapped_column(
        "cantidad_pendiente", Numeric(14, 3), server_default="0"
    )
    tokens_total: Mapped[int] = mapped_column("tokens_total", BigInteger, server_default="0")
    computed_at: Mapped[datetime] = mapped_column(
        "calculado_en", DateTime(timezone=True), server_default=func.now()
    )


class Budget(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "presupuestos"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"], ["clientes.id_organizacion", "clientes.id"]
        ),
        UniqueConstraint(
            "alcance",
            "id_organizacion",
            "id_cliente",
            "metrica",
            "periodo",
            name="un_presupuestos_alcance",
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint("alcance IN ('platform', 'tenant', 'customer')", name="alcance"),
        CheckConstraint(
            "(alcance = 'platform' AND id_organizacion IS NULL AND id_cliente IS NULL) OR "
            "(alcance = 'tenant' AND id_organizacion IS NOT NULL AND id_cliente IS NULL) OR "
            "(alcance = 'customer' AND id_organizacion IS NOT NULL AND id_cliente IS NOT NULL)",
            name="ambito",
        ),
        CheckConstraint(
            "metrica IN ('messages', 'ai_calls', 'ai_cost_usd', 'estimated_cost_usd')",
            name="metrica",
        ),
        CheckConstraint("periodo IN ('day', 'month')", name="periodo"),
        CheckConstraint("limite > 0", name="limite"),
        CheckConstraint("accion IN ('alert', 'block')", name="accion"),
    )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        "id_organizacion", ForeignKey("organizaciones.id")
    )
    scope_type: Mapped[str] = mapped_column("alcance", Text)
    customer_id: Mapped[uuid.UUID | None] = mapped_column("id_cliente")
    metric: Mapped[str] = mapped_column("metrica", Text)
    period: Mapped[str] = mapped_column("periodo", Text)
    limit_value: Mapped[Decimal] = mapped_column("limite", Numeric(14, 6))
    action: Mapped[str] = mapped_column("accion", Text)
    is_active: Mapped[bool] = mapped_column("activo", Boolean, server_default=text("true"))
    notified_period: Mapped[date | None] = mapped_column("periodo_notificado", Date)
    created_by: Mapped[uuid.UUID | None] = mapped_column("creado_por", ForeignKey("usuarios.id"))


class InfraCostEntry(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "costos_infraestructura"
    __table_args__ = (
        CheckConstraint("extract(day from mes_periodo) = 1", name="mes"),
        CheckConstraint(
            "servicio IN ('cloud_run', 'cloud_sql', 'pubsub', 'scheduler', 'secret_manager', "
            "'logging', 'artifact_registry', 'other')",
            name="servicio",
        ),
        CheckConstraint("importe_usd >= 0", name="importe"),
        CheckConstraint("fuente IN ('manual', 'csv')", name="fuente"),
    )
    period_month: Mapped[date] = mapped_column("mes_periodo", Date)
    service: Mapped[str] = mapped_column("servicio", Text)
    amount_usd: Mapped[Decimal] = mapped_column("importe_usd", Numeric(14, 6))
    source: Mapped[str] = mapped_column("fuente", Text)
    note: Mapped[str | None] = mapped_column("nota", Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column("creado_por", ForeignKey("usuarios.id"))
