"""memoria_desde_en_conversaciones

Revision ID: 7f06d887fa5a
Revises: e8e7bcaf1859
Create Date: 2026-11-09 16:32:23.829503+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7f06d887fa5a"
down_revision: str | None = "e8e7bcaf1859"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "conversaciones", sa.Column("memoria_desde", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("conversaciones", "memoria_desde")
