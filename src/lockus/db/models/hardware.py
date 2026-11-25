"""Global hardware catalog; contains no tenant or unit configuration."""

from datetime import date

from sqlalchemy import Boolean, CheckConstraint, Date, Index, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from lockus.db.base import Base, CreatedAt, UpdatedAt, UUIDPrimaryKey


class Hardware(UUIDPrimaryKey, CreatedAt, UpdatedAt, Base):
    __tablename__ = "catalogo_hardware"
    __table_args__ = (
        CheckConstraint(
            "estado_compatibilidad IN "
            "('compatible_verificado', 'incompatible_con_evidencia', 'no_verificado')",
            name="estado_compatibilidad",
        ),
        CheckConstraint(
            "estado_revision IN ('pendiente_revision', 'revisado')", name="estado_revision"
        ),
    )

    manufacturer: Mapped[str] = mapped_column("fabricante", Text)
    model: Mapped[str] = mapped_column("modelo", Text)
    type: Mapped[str] = mapped_column("tipo", Text)
    compat_status: Mapped[str] = mapped_column("estado_compatibilidad", Text)
    evidence_url: Mapped[str | None] = mapped_column("url_evidencia", Text)
    checked_at: Mapped[date | None] = mapped_column("verificado_en", Date)
    review_status: Mapped[str] = mapped_column("estado_revision", Text)
    notes: Mapped[str] = mapped_column("notas", Text)
    is_active: Mapped[bool] = mapped_column(
        "activo", Boolean, default=True, server_default=text("true")
    )


# Expression index also serves as the case-insensitive upsert target.
Index(
    "un_catalogo_hardware_fabricante_modelo",
    func.lower(Hardware.manufacturer),
    func.lower(Hardware.model),
    unique=True,
)
