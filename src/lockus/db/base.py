"""Metadata compartida y convencion estable para nombres de constraints."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, MetaData, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING_CONVENTION = {
    "ix": "idx_%(table_name)s_%(column_0_name)s",
    "uq": "un_%(table_name)s_%(column_0_name)s",
    "ck": "com_%(table_name)s_%(constraint_name)s",
    "fk": "cf_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "cp_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class UUIDPrimaryKey:
    id: Mapped[uuid.UUID] = mapped_column(
        "id", primary_key=True, default=uuid.uuid7, server_default=text("uuidv7()")
    )


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(
        "creado_en", DateTime(timezone=True), server_default=func.now()
    )


class UpdatedAt:
    updated_at: Mapped[datetime] = mapped_column(
        "actualizado_en", DateTime(timezone=True), server_default=func.now()
    )
