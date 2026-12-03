"""Credenciales cifradas y base persistente del acceso por WhatsApp."""

import uuid
from datetime import datetime

from sqlalchemy import (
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
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UUIDPrimaryKey
from lockus.db.models.customers import TenantOwned


class WhatsAppCredential(TenantOwned, UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "credenciales_whatsapp"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_contacto"],
            ["contactos.id_organizacion", "contactos.id"],
        ),
        CheckConstraint("usuario ~ '^[a-z0-9._-]{3,30}$'", name="usuario"),
        CheckConstraint("fallos >= 0", name="fallos"),
        CheckConstraint("vence_en > creado_en", name="vigencia"),
        Index(
            "un_credenciales_whatsapp_usuario",
            "id_organizacion",
            "usuario",
            unique=True,
            postgresql_where=text("revocado_en IS NULL"),
        ),
        Index(
            "un_credenciales_whatsapp_contacto",
            "id_organizacion",
            "id_contacto",
            unique=True,
            postgresql_where=text("revocado_en IS NULL"),
        ),
    )
    contact_id: Mapped[uuid.UUID] = mapped_column("id_contacto")
    username: Mapped[str] = mapped_column("usuario", Text)
    password_hash: Mapped[str] = mapped_column("huella_contrasena", Text)
    password_encrypted: Mapped[str] = mapped_column("contrasena_cifrada", Text)
    # Los actores pueden ser super_admin globales, sin organizacion propia.
    created_by: Mapped[uuid.UUID] = mapped_column("creado_por", ForeignKey("usuarios.id"))
    expires_at: Mapped[datetime] = mapped_column("vence_en", DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column("revocado_en", DateTime(timezone=True))
    failures: Mapped[int] = mapped_column("fallos", Integer, server_default=text("0"))
    locked_until: Mapped[datetime | None] = mapped_column(
        "bloqueado_hasta", DateTime(timezone=True)
    )
    last_used_at: Mapped[datetime | None] = mapped_column("ultimo_uso_en", DateTime(timezone=True))


class WhatsAppSession(TenantOwned, UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "sesiones_whatsapp"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id_organizacion", "id_usuario_acceso_wialon"],
            ["usuarios_acceso_wialon.id_organizacion", "usuarios_acceso_wialon.id"],
            name="cf_sesiones_whatsapp_usuario_wialon",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"],
            ["clientes.id_organizacion", "clientes.id"],
            name="cf_sesiones_whatsapp_cliente",
        ),
        CheckConstraint(
            "(metodo = 'lockus' AND id_usuario_acceso_wialon IS NULL AND id_cliente IS NULL "
            "AND unidades_visibles_wialon IS NULL) OR "
            "(metodo = 'wialon' AND id_usuario_acceso_wialon IS NOT NULL "
            "AND id_cliente IS NOT NULL "
            "AND unidades_visibles_wialon IS NOT NULL)",
            name="metodo",
        ),
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_contacto"],
            ["contactos.id_organizacion", "contactos.id"],
        ),
        CheckConstraint(r"telefono_e164 ~ '^\+[1-9][0-9]{7,14}$'", name="telefono_e164"),
        CheckConstraint("vence_en > iniciado_en", name="vigencia"),
        Index(
            "un_sesiones_whatsapp_contacto_activo",
            "id_organizacion",
            "id_contacto",
            unique=True,
            postgresql_where=text("revocado_en IS NULL"),
        ),
        Index(
            "un_sesiones_whatsapp_numero_activo",
            "id_organizacion",
            "telefono_e164",
            unique=True,
            postgresql_where=text("revocado_en IS NULL"),
        ),
    )
    contact_id: Mapped[uuid.UUID] = mapped_column("id_contacto")
    phone_e164: Mapped[str] = mapped_column("telefono_e164", Text)
    method: Mapped[str] = mapped_column("metodo", Text, server_default="lockus")
    wialon_user_id: Mapped[uuid.UUID | None] = mapped_column("id_usuario_acceso_wialon")
    customer_id: Mapped[uuid.UUID | None] = mapped_column("id_cliente")
    visible_wialon_units: Mapped[list[str] | None] = mapped_column(
        "unidades_visibles_wialon", ARRAY(Text)
    )
    started_at: Mapped[datetime] = mapped_column(
        "iniciado_en", DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column("vence_en", DateTime(timezone=True))
    last_message_at: Mapped[datetime | None] = mapped_column(
        "ultimo_mensaje_en", DateTime(timezone=True)
    )
    revoked_at: Mapped[datetime | None] = mapped_column("revocado_en", DateTime(timezone=True))
    revoked_by: Mapped[uuid.UUID | None] = mapped_column("revocado_por", ForeignKey("usuarios.id"))


class WhatsAppAccessState(TenantOwned, UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "estados_acceso_whatsapp"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint(
            "id_organizacion", "telefono_e164", name="un_estados_acceso_whatsapp_numero"
        ),
        CheckConstraint(r"telefono_e164 ~ '^\+[1-9][0-9]{7,14}$'", name="telefono_e164"),
        CheckConstraint(
            "estado IN ('esperando_opcion', 'esperando_usuario', 'esperando_contrasena')",
            name="estado",
        ),
        CheckConstraint("intentos >= 0 AND mensajes_acceso >= 0", name="contadores"),
    )
    phone_e164: Mapped[str] = mapped_column("telefono_e164", Text)
    status: Mapped[str] = mapped_column("estado", Text, server_default="esperando_usuario")
    candidate_username: Mapped[str | None] = mapped_column("usuario_candidato", Text)
    selected_option: Mapped[str | None] = mapped_column("opcion_clave", Text)
    attempts: Mapped[int] = mapped_column("intentos", Integer, server_default=text("0"))
    window_started_at: Mapped[datetime] = mapped_column(
        "ventana_iniciada_en", DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column("vence_en", DateTime(timezone=True))
    locked_until: Mapped[datetime | None] = mapped_column(
        "bloqueado_hasta", DateTime(timezone=True)
    )
    access_prompts: Mapped[int] = mapped_column(
        "mensajes_acceso", Integer, server_default=text("0")
    )
    prompts_started_at: Mapped[datetime] = mapped_column(
        "mensajes_desde", DateTime(timezone=True), server_default=func.now()
    )
    processed_wamids: Mapped[list[str]] = mapped_column(
        "wamids_procesados", ARRAY(Text), server_default=text("'{}'::text[]")
    )
    last_message_at: Mapped[datetime] = mapped_column(
        "ultimo_mensaje_en", DateTime(timezone=True), server_default=func.now()
    )
