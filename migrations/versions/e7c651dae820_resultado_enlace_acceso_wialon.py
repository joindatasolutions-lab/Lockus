"""Guardar el resultado del canje del enlace de acceso Wialon."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e7c651dae820"
down_revision: str | None = "9b148cbe1a17"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("enlaces_acceso_wialon", sa.Column("resultado", sa.Text()))
    op.execute(
        """
        WITH resultados AS (
            SELECT id_organizacion, id_entidad,
                   CASE WHEN bool_or(accion = 'wialon_access.resolved')
                        THEN 'exito' ELSE 'rechazo' END AS resultado
            FROM registros_auditoria
            WHERE accion IN ('wialon_access.resolved', 'wialon_access.rejected')
              AND tipo_entidad = 'wialon_access_link'
              AND creado_en > now() - interval '10 minutes'
            GROUP BY id_organizacion, id_entidad
        )
        UPDATE enlaces_acceso_wialon AS enlace
        SET resultado = resultados.resultado
        FROM resultados
        WHERE enlace.usado_en > now() - interval '10 minutes'
          AND enlace.id_organizacion = resultados.id_organizacion
          AND enlace.id::text = resultados.id_entidad
        """
    )
    op.create_check_constraint(
        op.f("com_enlaces_acceso_wialon_resultado"),
        "enlaces_acceso_wialon",
        "resultado IS NULL OR (resultado IN ('exito', 'rechazo') AND usado_en IS NOT NULL)",
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("com_enlaces_acceso_wialon_resultado"), "enlaces_acceso_wialon", type_="check"
    )
    op.drop_column("enlaces_acceso_wialon", "resultado")
