"""Single-use challenges tied to a WhatsApp access state."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UUIDPrimaryKey
from lockus.db.models.customers import TenantOwned


class WialonAccessLink(TenantOwned, UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "enlaces_acceso_wialon"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("huella_nonce"),
        CheckConstraint(
            "resultado IS NULL OR (resultado IN ('exito', 'rechazo') AND usado_en IS NOT NULL)",
            name="resultado",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_estado_acceso"],
            ["estados_acceso_whatsapp.id_organizacion", "estados_acceso_whatsapp.id"],
            name="cf_enlaces_wialon_id_organizacion_estado_acceso",
            ondelete="CASCADE",
        ),
        Index(
            "idx_enlaces_acceso_wialon_estado", "id_organizacion", "id_estado_acceso", "creado_en"
        ),
    )

    access_state_id: Mapped[UUID] = mapped_column("id_estado_acceso")
    selected_option: Mapped[str | None] = mapped_column("opcion_clave", Text)
    nonce_hash: Mapped[str] = mapped_column("huella_nonce", Text)
    expires_at: Mapped[datetime] = mapped_column("vence_en", DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column("usado_en", DateTime(timezone=True))
    result: Mapped[str | None] = mapped_column("resultado", Text)


class WialonUser(TenantOwned, UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "usuarios_acceso_wialon"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint(
            "id_organizacion", "id_usuario_wialon", name="un_usuarios_acceso_wialon_usuario"
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"],
            ["clientes.id_organizacion", "clientes.id"],
        ),
    )

    external_id: Mapped[str] = mapped_column("id_usuario_wialon", Text)
    name: Mapped[str] = mapped_column("nombre", Text)
    account_external_id: Mapped[str] = mapped_column("id_cuenta_wialon", Text)
    customer_id: Mapped[UUID | None] = mapped_column("id_cliente")
    last_rejection_reason: Mapped[str | None] = mapped_column("ultimo_motivo_rechazo", Text)
