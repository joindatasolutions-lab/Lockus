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
    __tablename__ = "tenants"
    __table_args__ = (
        CheckConstraint("slug ~ '^[a-z0-9][a-z0-9-]{1,38}$'", name="slug"),
        CheckConstraint("status IN ('active', 'suspended')", name="status"),
    )

    slug: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="active")
    test_mode: Mapped[bool] = mapped_column(server_default=text("false"))
    meta_waba_id: Mapped[str | None] = mapped_column(Text)
    meta_phone_number_id: Mapped[str | None] = mapped_column(Text, unique=True)
    default_timezone: Mapped[str] = mapped_column(Text, server_default="America/Mexico_City")


class User(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('super_admin', 'admin', 'operator', 'viewer')", name="role"),
        CheckConstraint("(role = 'super_admin') = (tenant_id IS NULL)", name="role_tenant"),
        UniqueConstraint("tenant_id", "id"),
    )

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tenants.id"))
    email: Mapped[str] = mapped_column(Text)
    display_name: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column(Text)
    password_encrypted: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    can_use_test_mode: Mapped[bool] = mapped_column(server_default=text("false"))
    must_change_password: Mapped[bool] = mapped_column(server_default=text("false"))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


Index("uq_users_email", func.lower(User.email), unique=True)


class Session(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "sessions"
    __table_args__ = (
        Index("ix_sessions_user_active", "user_id", postgresql_where=text("revoked_at IS NULL")),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tenants.id"))
    token_hash: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    csrf_hash: Mapped[bytes] = mapped_column(LargeBinary)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    idle_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    absolute_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(Text)


class LoginAttempt(UUIDPrimaryKey, Base):
    __tablename__ = "login_attempts"

    email_lower: Mapped[str] = mapped_column(Text)
    ip: Mapped[str | None] = mapped_column(INET)
    succeeded: Mapped[bool]
    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


Index("ix_login_attempts_email", LoginAttempt.email_lower, LoginAttempt.attempted_at.desc())
Index("ix_login_attempts_ip", LoginAttempt.ip, LoginAttempt.attempted_at.desc())


class AuditLog(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "audit_log"

    tenant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tenants.id"))
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    actor_role: Mapped[str | None] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    entity_type: Mapped[str | None] = mapped_column(Text)
    entity_id: Mapped[str | None] = mapped_column(Text)
    request_id: Mapped[str | None] = mapped_column(Text)
    ip: Mapped[str | None] = mapped_column(INET)
    detail: Mapped[dict[str, object]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))


Index("ix_audit_tenant_created", AuditLog.tenant_id, AuditLog.created_at.desc())
Index("ix_audit_action_created", AuditLog.action, AuditLog.created_at.desc())


class SystemSetting(UpdatedAt, Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[object] = mapped_column(JSONB)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class BreakGlassGrant(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "break_glass_grants"
    __table_args__ = (
        CheckConstraint("char_length(reason) >= 10", name="reason"),
        CheckConstraint(
            "expires_at > created_at AND expires_at <= created_at + interval '60 minutes'",
            name="window",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenants.id"))
    granted_to_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
