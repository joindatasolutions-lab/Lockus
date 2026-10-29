"""Frozen rate-card DDL for revision 95a8a4b2c51f."""

import sqlalchemy as sa
from alembic import op


def create_rates() -> None:
    op.create_table(
        "tarifas",
        sa.Column("proveedor", sa.Text(), nullable=False),
        sa.Column("clave", sa.Text(), nullable=False),
        sa.Column("pais", sa.Text(), server_default="*", nullable=False),
        sa.Column("unidad", sa.Text(), nullable=False),
        sa.Column("componente", sa.Text(), server_default="default", nullable=False),
        sa.Column("precio_usd", sa.Numeric(precision=14, scale=6), nullable=True),
        sa.Column("estado", sa.Text(), nullable=False),
        sa.Column("vigente_desde", sa.Date(), nullable=False),
        sa.Column("vigente_hasta", sa.Date(), nullable=True),
        sa.Column("url_fuente", sa.Text(), nullable=False),
        sa.Column("verificado_en", sa.Date(), nullable=False),
        sa.Column("creado_por", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column(
            "creado_en", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.CheckConstraint(
            "(estado = 'official') = (precio_usd IS NOT NULL)",
            name=op.f("com_tarifas_precio_estado"),
        ),
        sa.CheckConstraint(
            "componente IN ('default', 'input', 'cached_input', 'output')",
            name=op.f("com_tarifas_componente"),
        ),
        sa.CheckConstraint(
            "estado IN ('official', 'pending_official_rate')", name=op.f("com_tarifas_estado")
        ),
        sa.CheckConstraint(
            "proveedor IN ('meta_whatsapp', 'openai', 'gcp')", name=op.f("com_tarifas_proveedor")
        ),
        sa.CheckConstraint("unidad IN ('message', '1m_tokens')", name=op.f("com_tarifas_unidad")),
        sa.CheckConstraint(
            "precio_usd IS NULL OR precio_usd >= 0", name=op.f("com_tarifas_precio")
        ),
        sa.CheckConstraint(
            "vigente_hasta IS NULL OR vigente_hasta > vigente_desde",
            name=op.f("com_tarifas_vigencia"),
        ),
        sa.ForeignKeyConstraint(
            ["creado_por"], ["usuarios.id"], name=op.f("cf_tarifas_creado_por_usuarios")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("cp_tarifas")),
        sa.UniqueConstraint(
            "proveedor", "clave", "pais", "componente", "vigente_desde", name="un_tarifas_version"
        ),
    )
