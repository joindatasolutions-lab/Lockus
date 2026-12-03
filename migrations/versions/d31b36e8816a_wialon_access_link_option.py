"""Keep the selected WhatsApp menu option on each Wialon access link."""

import sqlalchemy as sa
from alembic import op

revision: str = "d31b36e8816a"
down_revision: str = "a4f103d7c82e"
branch_labels: tuple[str, ...] | None = None
depends_on: tuple[str, ...] | None = None


def upgrade() -> None:
    op.add_column("enlaces_acceso_wialon", sa.Column("opcion_clave", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("enlaces_acceso_wialon", "opcion_clave")
