"""whatsapp access menu option

Revision ID: a7c3d91b5e20
Revises: ece2a802c5d3
Create Date: 2026-12-01 18:00:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a7c3d91b5e20"
down_revision: str | None = "ece2a802c5d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "estados_acceso_whatsapp"
CHECK = "com_estados_acceso_whatsapp_estado"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("opcion_clave", sa.Text(), nullable=True))
    op.drop_constraint(op.f(CHECK), TABLE, type_="check")
    op.create_check_constraint(
        op.f(CHECK),
        TABLE,
        "estado IN ('esperando_opcion', 'esperando_usuario', 'esperando_contrasena')",
    )


def downgrade() -> None:
    # Rows waiting for an option would violate the old rule: they restart at the username step.
    op.execute(
        sa.text(
            "UPDATE estados_acceso_whatsapp SET estado = 'esperando_usuario' "
            "WHERE estado = 'esperando_opcion'"
        )
    )
    op.drop_constraint(op.f(CHECK), TABLE, type_="check")
    op.create_check_constraint(
        op.f(CHECK), TABLE, "estado IN ('esperando_usuario', 'esperando_contrasena')"
    )
    op.drop_column(TABLE, "opcion_clave")
