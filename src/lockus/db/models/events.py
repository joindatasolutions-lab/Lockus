"""Eventos GPS, reglas y mensajes salientes."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UpdatedAt, UUIDPrimaryKey


class MessageTemplate(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "plantillas_mensajes"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("id_organizacion", "nombre", name="un_plantillas_mensajes_nombre"),
        CheckConstraint(
            "categoria IN ('marketing', 'utility', 'authentication')", name="categoria"
        ),
        CheckConstraint(
            "estado IN ('draft', 'pending', 'approved', 'rejected', 'disabled')", name="estado"
        ),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    name: Mapped[str] = mapped_column("nombre", Text)
    meta_template_name: Mapped[str] = mapped_column("nombre_plantilla_meta", Text)
    language: Mapped[str] = mapped_column("idioma", Text, server_default="es_MX")
    category: Mapped[str] = mapped_column("categoria", Text)
    status: Mapped[str] = mapped_column("estado", Text, server_default="draft")
    body_preview: Mapped[str] = mapped_column("vista_previa_cuerpo", Text)
    param_names: Mapped[list[str]] = mapped_column(
        "nombres_parametros", ARRAY(Text), server_default=text("'{}'")
    )


class NotificationRule(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "reglas_notificacion"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"],
            ["clientes.id_organizacion", "clientes.id"],
            name="cf_reglas_notificacion_id_organizacion_clientes",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_plantilla"],
            ["plantillas_mensajes.id_organizacion", "plantillas_mensajes.id"],
            name="cf_reglas_notificacion_id_organizacion_plantillas_mensajes",
        ),
        CheckConstraint("caducidad_segundos BETWEEN 60 AND 86400", name="caducidad_segundos"),
        CheckConstraint("espera_segundos >= 0", name="espera_segundos"),
        Index(
            "idx_reglas_notificacion_busqueda",
            "id_organizacion",
            "id_cliente",
            "tipo_evento",
            postgresql_where=text("activa"),
        ),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    customer_id: Mapped[uuid.UUID] = mapped_column("id_cliente")
    name: Mapped[str] = mapped_column("nombre", Text)
    event_type: Mapped[str] = mapped_column("tipo_evento", Text)
    unit_ids: Mapped[list[uuid.UUID] | None] = mapped_column("ids_unidades", ARRAY(UUID))
    template_id: Mapped[uuid.UUID] = mapped_column("id_plantilla")
    param_bindings: Mapped[list[str]] = mapped_column(
        "fuentes_parametros", ARRAY(Text), server_default=text("'{}'")
    )
    stale_after_seconds: Mapped[int] = mapped_column(
        "caducidad_segundos", Integer, server_default=text("1800")
    )
    cooldown_seconds: Mapped[int] = mapped_column(
        "espera_segundos", Integer, server_default=text("0")
    )
    is_active: Mapped[bool] = mapped_column("activa", Boolean, server_default=text("true"))
    created_by: Mapped[uuid.UUID | None] = mapped_column("creado_por", ForeignKey("usuarios.id"))


class RuleRecipient(CreatedAt, Base):
    __tablename__ = "destinatarios_reglas"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id_organizacion", "id_regla"],
            ["reglas_notificacion.id_organizacion", "reglas_notificacion.id"],
            name="cf_destinatarios_reglas_id_organizacion_reglas_notificacion",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_contacto"],
            ["contactos.id_organizacion", "contactos.id"],
            name="cf_destinatarios_reglas_id_organizacion_contactos",
        ),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", primary_key=True)
    rule_id: Mapped[uuid.UUID] = mapped_column("id_regla", primary_key=True)
    contact_id: Mapped[uuid.UUID] = mapped_column("id_contacto", primary_key=True)


class GpsEvent(Base):
    __tablename__ = "eventos_gps"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id_organizacion", "id_integracion"],
            ["integraciones_wialon.id_organizacion", "integraciones_wialon.id"],
            name="cf_eventos_gps_id_organizacion_integraciones_wialon",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_unidad"],
            ["unidades.id_organizacion", "unidades.id"],
            name="cf_eventos_gps_id_organizacion_unidades",
        ),
        CheckConstraint("latitud BETWEEN -90 AND 90", name="latitud"),
        CheckConstraint("longitud BETWEEN -180 AND 180", name="longitud"),
        CheckConstraint("velocidad_kmh >= 0", name="velocidad_kmh"),
        Index(
            "idx_eventos_gps_unidad_fecha", "id_organizacion", "id_unidad", text("ocurrido_en DESC")
        ),
        Index(
            "un_eventos_gps_externo",
            "id_integracion",
            "id_evento_externo",
            "ocurrido_en",
            unique=True,
            postgresql_where=text("id_evento_externo IS NOT NULL"),
        ),
        {"postgresql_partition_by": "RANGE (ocurrido_en)"},
    )
    id: Mapped[uuid.UUID] = mapped_column(
        "id", primary_key=True, default=uuid.uuid7, server_default=text("uuidv7()")
    )
    occurred_at: Mapped[datetime] = mapped_column(
        "ocurrido_en", DateTime(timezone=True), primary_key=True
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    integration_id: Mapped[uuid.UUID] = mapped_column("id_integracion")
    unit_id: Mapped[uuid.UUID] = mapped_column("id_unidad")
    event_type: Mapped[str] = mapped_column("tipo_evento", Text)
    received_at: Mapped[datetime] = mapped_column(
        "recibido_en", DateTime(timezone=True), server_default=func.now()
    )
    lat: Mapped[Decimal | None] = mapped_column("latitud", Numeric(9, 6))
    lon: Mapped[Decimal | None] = mapped_column("longitud", Numeric(9, 6))
    speed_kmh: Mapped[Decimal | None] = mapped_column("velocidad_kmh", Numeric(6, 1))
    address: Mapped[str | None] = mapped_column("direccion", Text)
    geofence: Mapped[str | None] = mapped_column("geocerca", Text)
    external_event_id: Mapped[str | None] = mapped_column("id_evento_externo", Text)
    inbox_event_id: Mapped[uuid.UUID | None] = mapped_column("id_evento_entrada")
    raw_payload_id: Mapped[uuid.UUID | None] = mapped_column("id_carga_cruda")


class OutboundMessage(Base):
    __tablename__ = "mensajes_salientes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id_organizacion", "id_contacto"],
            ["contactos.id_organizacion", "contactos.id"],
            name="cf_mensajes_salientes_id_organizacion_contactos",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"],
            ["clientes.id_organizacion", "clientes.id"],
            name="cf_mensajes_salientes_id_organizacion_clientes",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_regla"],
            ["reglas_notificacion.id_organizacion", "reglas_notificacion.id"],
            name="cf_mensajes_salientes_id_organizacion_reglas_notificacion",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_plantilla"],
            ["plantillas_mensajes.id_organizacion", "plantillas_mensajes.id"],
            name="cf_mensajes_salientes_id_organizacion_plantillas_mensajes",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_conversacion"],
            ["conversaciones.id_organizacion", "conversaciones.id"],
            name="cf_mensajes_salientes_id_organizacion_conversaciones",
        ),
        CheckConstraint("tipo IN ('template', 'text')", name="tipo"),
        CheckConstraint(
            "categoria IN ('marketing', 'utility', 'authentication', 'service')", name="categoria"
        ),
        CheckConstraint(
            "estado IN ('queued', 'sending', 'sent', 'delivered', 'read', "
            "'failed', 'expired', 'blocked_by_budget')",
            name="estado",
        ),
        CheckConstraint("proveedor IN ('meta', 'fake')", name="proveedor"),
        CheckConstraint(
            r"telefono_destino_e164 ~ '^\+[1-9][0-9]{7,14}$'", name="telefono_destino_e164"
        ),
        CheckConstraint(
            "id_contacto IS NOT NULL OR telefono_destino_e164 IS NOT NULL", name="destinatario"
        ),
        Index("idx_mensajes_salientes_wamid", "wamid", postgresql_where=text("wamid IS NOT NULL")),
        Index(
            "idx_mensajes_salientes_organizacion_fecha", "id_organizacion", text("creado_en DESC")
        ),
        Index(
            "idx_mensajes_salientes_cliente_fecha",
            "id_organizacion",
            "id_cliente",
            text("creado_en DESC"),
        ),
        Index(
            "idx_mensajes_salientes_enviando",
            "envio_iniciado_en",
            postgresql_where=text("estado = 'sending'"),
        ),
        {"postgresql_partition_by": "RANGE (creado_en)"},
    )
    id: Mapped[uuid.UUID] = mapped_column(
        "id", primary_key=True, default=uuid.uuid7, server_default=text("uuidv7()")
    )
    created_at: Mapped[datetime] = mapped_column(
        "creado_en", DateTime(timezone=True), primary_key=True, server_default=func.now()
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    customer_id: Mapped[uuid.UUID | None] = mapped_column("id_cliente")
    contact_id: Mapped[uuid.UUID | None] = mapped_column("id_contacto")
    destination_phone_e164: Mapped[str | None] = mapped_column("telefono_destino_e164", Text)
    authentication: Mapped[bool] = mapped_column(
        "autenticacion", Boolean, server_default=text("false")
    )
    conversation_id: Mapped[uuid.UUID | None] = mapped_column("id_conversacion")
    rule_id: Mapped[uuid.UUID | None] = mapped_column("id_regla")
    template_id: Mapped[uuid.UUID | None] = mapped_column("id_plantilla")
    gps_event_id: Mapped[uuid.UUID | None] = mapped_column("id_evento_gps")
    test_run_id: Mapped[uuid.UUID | None] = mapped_column("id_ejecucion_prueba")
    kind: Mapped[str] = mapped_column("tipo", Text)
    category: Mapped[str] = mapped_column("categoria", Text)
    body_rendered: Mapped[str] = mapped_column("cuerpo_renderizado", Text)
    params: Mapped[list[str]] = mapped_column(
        "parametros", JSONB, server_default=text("'[]'::jsonb")
    )
    status: Mapped[str] = mapped_column("estado", Text, server_default="queued")
    failure_code: Mapped[str | None] = mapped_column("codigo_fallo", Text)
    wamid: Mapped[str | None] = mapped_column("wamid", Text)
    provider: Mapped[str | None] = mapped_column("proveedor", Text)
    attempts: Mapped[int] = mapped_column("intentos", Integer, server_default=text("0"))
    sending_started_at: Mapped[datetime | None] = mapped_column(
        "envio_iniciado_en", DateTime(timezone=True)
    )
    sent_at: Mapped[datetime | None] = mapped_column("enviado_en", DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column("entregado_en", DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column("leido_en", DateTime(timezone=True))
