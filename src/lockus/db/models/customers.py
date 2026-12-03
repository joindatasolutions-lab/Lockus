"""Clientes, contactos e historicos; nombres fisicos del glosario normativo."""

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
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UpdatedAt, UUIDPrimaryKey


class TenantOwned:
    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", ForeignKey("organizaciones.id"))


class Customer(TenantOwned, UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "clientes"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        CheckConstraint("estado IN ('active', 'inactive')", name="estado"),
    )

    name: Mapped[str] = mapped_column("nombre", Text)
    legal_name: Mapped[str | None] = mapped_column("razon_social", Text)
    external_ref: Mapped[str | None] = mapped_column("referencia_externa", Text)
    status: Mapped[str] = mapped_column("estado", Text, server_default="active")
    notes: Mapped[str | None] = mapped_column("notas", Text)


Index("un_clientes_nombre", Customer.tenant_id, func.lower(Customer.name), unique=True)


class Contact(TenantOwned, UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "contactos"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        UniqueConstraint("id_organizacion", "telefono_e164", name="un_contactos_telefono_e164"),
        CheckConstraint(r"telefono_e164 ~ '^\+[1-9][0-9]{7,14}$'", name="telefono_e164"),
        CheckConstraint("estado IN ('active', 'blocked')", name="estado"),
    )

    full_name: Mapped[str] = mapped_column("nombre_completo", Text)
    phone_e164: Mapped[str] = mapped_column("telefono_e164", Text)
    status: Mapped[str] = mapped_column("estado", Text, server_default="active")


class CustomerContact(CreatedAt, Base):
    __tablename__ = "clientes_contactos"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"],
            ["clientes.id_organizacion", "clientes.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_contacto"],
            ["contactos.id_organizacion", "contactos.id"],
            name="cf_clientes_contactos_id_organizacion_contactos",
            ondelete="CASCADE",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column("id_organizacion", primary_key=True)
    customer_id: Mapped[uuid.UUID] = mapped_column("id_cliente", primary_key=True)
    contact_id: Mapped[uuid.UUID] = mapped_column("id_contacto", primary_key=True)
    relationship: Mapped[str | None] = mapped_column("relacion", Text)


class ConsentRecord(TenantOwned, UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "registros_consentimiento"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_contacto"],
            ["contactos.id_organizacion", "contactos.id"],
            name="cf_registros_consentimiento_id_organizacion_contactos",
        ),
        CheckConstraint("decision IN ('opt_in', 'opt_out')", name="decision"),
        CheckConstraint(
            "origen IN ('web_form', 'whatsapp_reply', 'admin_import', "
            "'customer_contract', 'wialon_login')",
            name="origen",
        ),
    )

    contact_id: Mapped[uuid.UUID] = mapped_column("id_contacto")
    decision: Mapped[str] = mapped_column("decision", Text)
    source: Mapped[str] = mapped_column("origen", Text)
    evidence: Mapped[str | None] = mapped_column("evidencia", Text)
    occurred_at: Mapped[datetime] = mapped_column("ocurrido_en", DateTime(timezone=True))
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(
        "registrado_por", ForeignKey("usuarios.id")
    )


Index(
    "idx_registros_consentimiento_contacto",
    ConsentRecord.tenant_id,
    ConsentRecord.contact_id,
    ConsentRecord.occurred_at.desc(),
    ConsentRecord.id.desc(),
)


class UnitCustomerAssignment(TenantOwned, UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "asignaciones_unidades"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_unidad"],
            ["unidades.id_organizacion", "unidades.id"],
            name="cf_asignaciones_unidades_id_organizacion_unidades",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"],
            ["clientes.id_organizacion", "clientes.id"],
            name="cf_asignaciones_unidades_id_organizacion_clientes",
        ),
        CheckConstraint("valido_hasta IS NULL OR valido_hasta > valido_desde", name="vigencia"),
        ExcludeConstraint(
            ("id_organizacion", "="),
            ("id_unidad", "="),
            (text("tstzrange(valido_desde, valido_hasta, '[)')"), "&&"),
            using="gist",
            name="com_asignaciones_unidades_sin_solapes",
        ),
    )

    unit_id: Mapped[uuid.UUID] = mapped_column("id_unidad")
    customer_id: Mapped[uuid.UUID] = mapped_column("id_cliente")
    valid_from: Mapped[datetime] = mapped_column("valido_desde", DateTime(timezone=True))
    valid_to: Mapped[datetime | None] = mapped_column("valido_hasta", DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column("creado_por", ForeignKey("usuarios.id"))


class UnitAccessGrant(TenantOwned, UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "permisos_acceso_unidades"
    __table_args__ = (
        UniqueConstraint("id_organizacion", "id"),
        ForeignKeyConstraint(
            ["id_organizacion", "id_contacto"],
            ["contactos.id_organizacion", "contactos.id"],
            name="cf_permisos_acceso_unidades_id_organizacion_contactos",
        ),
        ForeignKeyConstraint(
            ["id_organizacion", "id_unidad"],
            ["unidades.id_organizacion", "unidades.id"],
            name="cf_permisos_acceso_unidades_id_organizacion_unidades",
        ),
        CheckConstraint("valido_hasta IS NULL OR valido_hasta > valido_desde", name="vigencia"),
        Index(
            "idx_permisos_acceso_unidades_contacto_vigente",
            "id_organizacion",
            "id_contacto",
            postgresql_where=text("revocado_en IS NULL"),
        ),
        Index(
            "un_permisos_acceso_unidades_vigentes",
            "id_organizacion",
            "id_contacto",
            "id_unidad",
            unique=True,
            postgresql_where=text("revocado_en IS NULL"),
        ),
    )

    contact_id: Mapped[uuid.UUID] = mapped_column("id_contacto")
    unit_id: Mapped[uuid.UUID] = mapped_column("id_unidad")
    granted_by: Mapped[uuid.UUID | None] = mapped_column("otorgado_por", ForeignKey("usuarios.id"))
    valid_from: Mapped[datetime] = mapped_column(
        "valido_desde", DateTime(timezone=True), server_default=func.now()
    )
    valid_until: Mapped[datetime | None] = mapped_column("valido_hasta", DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column("revocado_en", DateTime(timezone=True))
