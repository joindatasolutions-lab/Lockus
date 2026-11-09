"""Conversation and inbound message storage."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UpdatedAt, UUIDPrimaryKey


class Conversation(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "conversaciones"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("id_organizacion", "id_contacto", name="un_conversaciones_contacto"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_contacto"],
            ["contactos.id_organizacion", "contactos.id"],
            name="cf_conversaciones_id_organizacion_contactos",
        ),
        CheckConstraint("estado IN ('open', 'closed')", name="estado"),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    contact_id: Mapped[uuid.UUID] = mapped_column("id_contacto")
    status: Mapped[str] = mapped_column("estado", Text, server_default="open")
    last_inbound_at: Mapped[datetime | None] = mapped_column(
        "ultimo_entrante_en", DateTime(timezone=True)
    )
    window_expires_at: Mapped[datetime | None] = mapped_column(
        "ventana_vence_en", DateTime(timezone=True)
    )
    memory_since: Mapped[datetime | None] = mapped_column("memoria_desde", DateTime(timezone=True))
    needs_human: Mapped[bool] = mapped_column(
        "requiere_persona", Boolean, server_default=text("false")
    )


class InboundMessage(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "mensajes_entrantes"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("id_organizacion", "wamid", name="un_mensajes_entrantes_wamid"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_conversacion"],
            ["conversaciones.id_organizacion", "conversaciones.id"],
            name="cf_mensajes_entrantes_id_organizacion_conversaciones",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_contacto"],
            ["contactos.id_organizacion", "contactos.id"],
            name="cf_mensajes_entrantes_id_organizacion_contactos",
        ),
        Index(
            "idx_mensajes_entrantes_conversacion",
            "id_organizacion",
            "id_conversacion",
            text("recibido_en DESC"),
        ),
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    conversation_id: Mapped[uuid.UUID] = mapped_column("id_conversacion")
    contact_id: Mapped[uuid.UUID] = mapped_column("id_contacto")
    wamid: Mapped[str] = mapped_column("wamid", Text)
    msg_type: Mapped[str] = mapped_column("tipo_mensaje", Text)
    body: Mapped[str | None] = mapped_column("cuerpo", Text)
    received_at: Mapped[datetime] = mapped_column("recibido_en", DateTime(timezone=True))
    inbox_event_id: Mapped[uuid.UUID | None] = mapped_column("id_evento_entrada")
    ai_run_id: Mapped[uuid.UUID | None] = mapped_column("id_ejecucion_ia")
