"""Las siete tablas del nucleo (§4); las excepciones globales admiten tenant nulo."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UpdatedAt, UUIDPrimaryKey


class Tenant(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "organizaciones"
    __table_args__ = (
        CheckConstraint(
            "identificador_url ~ '^[a-z0-9][a-z0-9-]{1,38}$'", name="identificador_url"
        ),
        CheckConstraint("estado IN ('active', 'suspended')", name="estado"),
    )

    slug: Mapped[str] = mapped_column("identificador_url", Text, unique=True)
    name: Mapped[str] = mapped_column("nombre", Text)
    status: Mapped[str] = mapped_column("estado", Text, server_default="active")
    test_mode: Mapped[bool] = mapped_column("modo_prueba", server_default=text("false"))
    meta_waba_id: Mapped[str | None] = mapped_column("id_cuenta_whatsapp_meta", Text)
    meta_phone_number_id: Mapped[str | None] = mapped_column(
        "id_numero_telefono_meta", Text, unique=True
    )
    default_timezone: Mapped[str] = mapped_column(
        "zona_horaria_predeterminada", Text, server_default="America/Mexico_City"
    )


class User(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "usuarios"
    __table_args__ = (
        CheckConstraint("rol IN ('super_admin', 'admin', 'operator', 'viewer')", name="rol"),
        CheckConstraint(
            "(rol = 'super_admin') = (id_organizacion IS NULL)", name="rol_organizacion"
        ),
        UniqueConstraint("id_organizacion", "id"),
    )

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        "id_organizacion", ForeignKey("organizaciones.id")
    )
    email: Mapped[str] = mapped_column("correo", Text)
    display_name: Mapped[str] = mapped_column("nombre_visible", Text)
    password_hash: Mapped[str] = mapped_column("huella_contrasena", Text)
    password_encrypted: Mapped[str | None] = mapped_column("contrasena_cifrada", Text)
    role: Mapped[str] = mapped_column("rol", Text)
    is_active: Mapped[bool] = mapped_column("activo", server_default=text("true"))
    can_use_test_mode: Mapped[bool] = mapped_column(
        "puede_usar_modo_prueba", server_default=text("false")
    )
    must_change_password: Mapped[bool] = mapped_column(
        "debe_cambiar_contrasena", server_default=text("false")
    )
    last_login_at: Mapped[datetime | None] = mapped_column(
        "ultimo_acceso_en", DateTime(timezone=True)
    )


Index("un_usuarios_correo", func.lower(User.email), unique=True)


class Session(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "sesiones"
    __table_args__ = (
        Index(
            "idx_sesiones_usuario_vigente",
            "id_usuario",
            postgresql_where=text("revocado_en IS NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        "id_usuario", ForeignKey("usuarios.id", ondelete="CASCADE")
    )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        "id_organizacion", ForeignKey("organizaciones.id")
    )
    token_hash: Mapped[bytes] = mapped_column("huella_credencial", LargeBinary, unique=True)
    csrf_hash: Mapped[bytes] = mapped_column("huella_csrf", LargeBinary)
    last_seen_at: Mapped[datetime] = mapped_column(
        "ultima_actividad_en", DateTime(timezone=True), server_default=func.now()
    )
    idle_expires_at: Mapped[datetime] = mapped_column(
        "vence_por_inactividad_en", DateTime(timezone=True)
    )
    absolute_expires_at: Mapped[datetime] = mapped_column(
        "vence_absolutamente_en", DateTime(timezone=True)
    )
    revoked_at: Mapped[datetime | None] = mapped_column("revocado_en", DateTime(timezone=True))
    ip: Mapped[str | None] = mapped_column("ip", INET)
    user_agent: Mapped[str | None] = mapped_column("agente_usuario", Text)


class LoginAttempt(UUIDPrimaryKey, Base):
    __tablename__ = "intentos_acceso"

    email_lower: Mapped[str] = mapped_column("correo_minusculas", Text)
    ip: Mapped[str | None] = mapped_column("ip", INET)
    succeeded: Mapped[bool] = mapped_column("exitoso")
    attempted_at: Mapped[datetime] = mapped_column(
        "intentado_en", DateTime(timezone=True), server_default=func.now()
    )


Index("idx_intentos_acceso_correo", LoginAttempt.email_lower, LoginAttempt.attempted_at.desc())
Index("idx_intentos_acceso_ip", LoginAttempt.ip, LoginAttempt.attempted_at.desc())


class AuditLog(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "registros_auditoria"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        "id_organizacion", ForeignKey("organizaciones.id")
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        "id_usuario_actor", ForeignKey("usuarios.id")
    )
    actor_role: Mapped[str | None] = mapped_column("rol_actor", Text)
    action: Mapped[str] = mapped_column("accion", Text)
    entity_type: Mapped[str | None] = mapped_column("tipo_entidad", Text)
    entity_id: Mapped[str | None] = mapped_column("id_entidad", Text)
    request_id: Mapped[str | None] = mapped_column("id_solicitud", Text)
    ip: Mapped[str | None] = mapped_column("ip", INET)
    detail: Mapped[dict[str, object]] = mapped_column(
        "detalle", JSONB, server_default=text("'{}'::jsonb")
    )


Index("idx_registros_auditoria_organizacion_creado", AuditLog.tenant_id, AuditLog.created_at.desc())
Index("idx_registros_auditoria_accion_creado", AuditLog.action, AuditLog.created_at.desc())


class SystemSetting(UpdatedAt, Base):
    __tablename__ = "ajustes_sistema"

    key: Mapped[str] = mapped_column("clave", Text, primary_key=True)
    value: Mapped[object] = mapped_column("valor", JSONB)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        "actualizado_por", ForeignKey("usuarios.id")
    )


class BreakGlassGrant(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "permisos_emergencia"
    __table_args__ = (
        CheckConstraint("char_length(motivo) >= 10", name="motivo"),
        CheckConstraint(
            "vence_en > creado_en AND vence_en <= creado_en + interval '60 minutes'",
            name="ventana",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))
    granted_to_user_id: Mapped[uuid.UUID] = mapped_column(
        "id_usuario_beneficiario", ForeignKey("usuarios.id")
    )
    reason: Mapped[str] = mapped_column("motivo", Text)
    expires_at: Mapped[datetime] = mapped_column("vence_en", DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column("revocado_en", DateTime(timezone=True))
