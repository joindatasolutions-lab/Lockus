"""catalogo hardware

Revision ID: ece2a802c5d3
Revises: 7f06d887fa5a
Create Date: 2026-11-25 00:27:35.088496+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "ece2a802c5d3"
down_revision: str | None = "7f06d887fa5a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalogo_hardware",
        sa.Column("fabricante", sa.Text(), nullable=False),
        sa.Column("modelo", sa.Text(), nullable=False),
        sa.Column("tipo", sa.Text(), nullable=False),
        sa.Column("estado_compatibilidad", sa.Text(), nullable=False),
        sa.Column("url_evidencia", sa.Text(), nullable=True),
        sa.Column("verificado_en", sa.Date(), nullable=True),
        sa.Column("estado_revision", sa.Text(), nullable=False),
        sa.Column("notas", sa.Text(), nullable=False),
        sa.Column("activo", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "actualizado_en",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "estado_compatibilidad IN "
            "('compatible_verificado', 'incompatible_con_evidencia', 'no_verificado')",
            name=op.f("com_catalogo_hardware_estado_compatibilidad"),
        ),
        sa.CheckConstraint(
            "estado_revision IN ('pendiente_revision', 'revisado')",
            name=op.f("com_catalogo_hardware_estado_revision"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("cp_catalogo_hardware")),
    )
    op.create_index(
        "un_catalogo_hardware_fabricante_modelo",
        "catalogo_hardware",
        [sa.text("lower(fabricante)"), sa.text("lower(modelo)")],
        unique=True,
    )
    # PostgreSQL 18 NOT NULL constraints use the same Spanish naming as other tables.
    rows = op.get_bind().exec_driver_sql(
        "SELECT c.conname, a.attname FROM pg_constraint c "
        "JOIN pg_class t ON t.oid = c.conrelid "
        "JOIN pg_namespace n ON n.oid = t.relnamespace "
        "JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = c.conkey[1] "
        "WHERE n.nspname = 'public' AND t.relname = 'catalogo_hardware' AND c.contype = 'n'"
    )
    for old, column in rows:
        op.execute(
            f'ALTER TABLE "catalogo_hardware" RENAME CONSTRAINT "{old}" '
            f'TO "ob_catalogo_hardware_{column}"'
        )


def downgrade() -> None:
    op.drop_index("un_catalogo_hardware_fabricante_modelo", table_name="catalogo_hardware")
    op.drop_table("catalogo_hardware")
