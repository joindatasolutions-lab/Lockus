"""gps event geofence

Revision ID: 64d37c9a5f12
Revises: a7c3d91b5e20
Create Date: 2026-12-02 22:00:00.000000+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "64d37c9a5f12"
down_revision: str | None = "a7c3d91b5e20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nombre de la geocerca que envia Wialon (%ZONE%). En la tabla particionada la columna
    # se agrega al padre y PostgreSQL la propaga a todas las particiones.
    op.add_column("eventos_gps", sa.Column("geocerca", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("eventos_gps", "geocerca")
