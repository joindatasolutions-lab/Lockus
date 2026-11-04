"""Global, curated product help; never contains tenant configuration."""

from sqlalchemy import Boolean, CheckConstraint, Index, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UpdatedAt, UUIDPrimaryKey

# Keep this expression identical in the index and the search query.
# Escrita en la forma normalizada que PostgreSQL guarda, para que `alembic check` no vea deriva.
SEARCH_VECTOR = "to_tsvector('spanish'::regconfig, ((titulo || ' '::text) || cuerpo))"


class HelpArticle(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "articulos_ayuda"
    __table_args__ = (
        UniqueConstraint("titulo"),
        CheckConstraint("audiencia IN ('contacto', 'operador', 'ambos')", name="audiencia"),
        Index("idx_articulos_ayuda_busqueda", text(SEARCH_VECTOR), postgresql_using="gin"),
    )

    title: Mapped[str] = mapped_column("titulo", Text)
    body: Mapped[str] = mapped_column("cuerpo", Text)
    source: Mapped[str] = mapped_column("fuente", Text)
    audience: Mapped[str] = mapped_column("audiencia", Text)
    is_active: Mapped[bool] = mapped_column(
        "activo", Boolean, default=True, server_default=text("true")
    )
