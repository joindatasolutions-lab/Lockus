"""wialon user rejection reason

Revision ID: 9b148cbe1a17
Revises: d31b36e8816a
Create Date: 2026-12-03 05:58:21.317769+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9b148cbe1a17"
down_revision: str | None = "d31b36e8816a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "usuarios_acceso_wialon", sa.Column("ultimo_motivo_rechazo", sa.Text(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("usuarios_acceso_wialon", "ultimo_motivo_rechazo")
