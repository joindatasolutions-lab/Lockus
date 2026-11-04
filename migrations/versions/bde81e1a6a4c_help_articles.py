"""help articles

Revision ID: bde81e1a6a4c
Revises: cd86945dbfd0
Create Date: 2026-11-03 22:57:50.569112+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "bde81e1a6a4c"
down_revision: str | None = "cd86945dbfd0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "articulos_ayuda",
        sa.Column("titulo", sa.Text(), nullable=False),
        sa.Column("cuerpo", sa.Text(), nullable=False),
        sa.Column("fuente", sa.Text(), nullable=False),
        sa.Column("audiencia", sa.Text(), nullable=False),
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
            "audiencia IN ('contacto', 'operador', 'ambos')",
            name=op.f("com_articulos_ayuda_audiencia"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("cp_articulos_ayuda")),
        sa.UniqueConstraint("titulo", name=op.f("un_articulos_ayuda_titulo")),
    )
    op.create_index(
        "idx_articulos_ayuda_busqueda",
        "articulos_ayuda",
        [sa.text("to_tsvector('spanish'::regconfig, titulo || ' ' || cuerpo)")],
        postgresql_using="gin",
    )
    # PostgreSQL 18 exposes NOT NULL names; SQLAlchemy does not model them.
    rows = op.get_bind().exec_driver_sql(
        "SELECT c.conname, a.attname FROM pg_constraint c "
        "JOIN pg_class t ON t.oid = c.conrelid "
        "JOIN pg_namespace n ON n.oid = t.relnamespace "
        "JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = c.conkey[1] "
        "WHERE n.nspname = 'public' AND t.relname = 'articulos_ayuda' AND c.contype = 'n'"
    )
    for old, column in rows:
        op.execute(
            f'ALTER TABLE "articulos_ayuda" RENAME CONSTRAINT "{old}" '
            f'TO "ob_articulos_ayuda_{column}"'
        )


def downgrade() -> None:
    op.drop_index("idx_articulos_ayuda_busqueda", table_name="articulos_ayuda")
    op.drop_table("articulos_ayuda")
