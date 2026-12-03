"""Enlaces de acceso de un solo uso para Wialon."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c62ae52a3714"
down_revision: str | None = "64d37c9a5f12"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "enlaces_acceso_wialon",
        sa.Column("id_organizacion", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("id_estado_acceso", sa.Uuid(), nullable=False),
        sa.Column("huella_nonce", sa.Text(), nullable=False),
        sa.Column("vence_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usado_en", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="cp_enlaces_acceso_wialon"),
        sa.UniqueConstraint(
            "id_organizacion", "id", name="un_enlaces_acceso_wialon_id_organizacion"
        ),
        sa.UniqueConstraint("huella_nonce", name="un_enlaces_acceso_wialon_huella_nonce"),
        sa.ForeignKeyConstraint(
            ["id_organizacion"],
            ["organizaciones.id"],
            name="cf_enlaces_acceso_wialon_id_organizacion_organizaciones",
        ),
        sa.ForeignKeyConstraint(
            ["id_organizacion", "id_estado_acceso"],
            ["estados_acceso_whatsapp.id_organizacion", "estados_acceso_whatsapp.id"],
            name="cf_enlaces_wialon_id_organizacion_estado_acceso",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "idx_enlaces_acceso_wialon_estado",
        "enlaces_acceso_wialon",
        ["id_organizacion", "id_estado_acceso", "creado_en"],
    )

    op.create_table(
        "usuarios_acceso_wialon",
        sa.Column("id_organizacion", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("id_usuario_wialon", sa.Text(), nullable=False),
        sa.Column("nombre", sa.Text(), nullable=False),
        sa.Column("id_cuenta_wialon", sa.Text(), nullable=False),
        sa.Column("id_cliente", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="cp_usuarios_acceso_wialon"),
        sa.UniqueConstraint(
            "id_organizacion", "id", name="un_usuarios_acceso_wialon_id_organizacion"
        ),
        sa.UniqueConstraint(
            "id_organizacion", "id_usuario_wialon", name="un_usuarios_acceso_wialon_usuario"
        ),
        sa.ForeignKeyConstraint(
            ["id_organizacion"],
            ["organizaciones.id"],
            name="cf_usuarios_acceso_wialon_id_organizacion_organizaciones",
        ),
        sa.ForeignKeyConstraint(
            ["id_organizacion", "id_cliente"],
            ["clientes.id_organizacion", "clientes.id"],
            name="cf_usuarios_acceso_wialon_id_organizacion_clientes",
        ),
    )

    # PostgreSQL 18 exposes NOT NULL constraints in pg_constraint.
    for table, column in (
        ("enlaces_acceso_wialon", "id_organizacion"),
        ("enlaces_acceso_wialon", "id"),
        ("enlaces_acceso_wialon", "creado_en"),
        ("enlaces_acceso_wialon", "id_estado_acceso"),
        ("enlaces_acceso_wialon", "huella_nonce"),
        ("enlaces_acceso_wialon", "vence_en"),
        ("usuarios_acceso_wialon", "id_organizacion"),
        ("usuarios_acceso_wialon", "id"),
        ("usuarios_acceso_wialon", "creado_en"),
        ("usuarios_acceso_wialon", "id_usuario_wialon"),
        ("usuarios_acceso_wialon", "nombre"),
        ("usuarios_acceso_wialon", "id_cuenta_wialon"),
    ):
        op.execute(
            f"ALTER TABLE {table} RENAME CONSTRAINT {table}_{column}_not_null "
            f"TO ob_{table}_{column}"
        )


def downgrade() -> None:
    op.drop_table("usuarios_acceso_wialon")
    op.drop_table("enlaces_acceso_wialon")
