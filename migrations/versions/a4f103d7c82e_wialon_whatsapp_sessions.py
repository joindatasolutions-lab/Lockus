"""Sesiones de WhatsApp con alcance Wialon y consentimiento del chat."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision: str = "a4f103d7c82e"
down_revision: str | None = "c62ae52a3714"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SESSIONS = "sesiones_whatsapp"
_CONSENT = "registros_consentimiento"
_ORIGIN = "com_registros_consentimiento_origen"
_PREVIOUS = "'web_form', 'whatsapp_reply', 'admin_import', 'customer_contract'"
_METHOD = "com_sesiones_whatsapp_metodo"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE sesiones_whatsapp ADD COLUMN metodo TEXT DEFAULT 'lockus' "
        "CONSTRAINT ob_sesiones_whatsapp_metodo NOT NULL"
    )
    op.add_column(_SESSIONS, sa.Column("id_usuario_acceso_wialon", sa.Uuid()))
    op.add_column(_SESSIONS, sa.Column("id_cliente", sa.Uuid()))
    op.add_column(_SESSIONS, sa.Column("unidades_visibles_wialon", ARRAY(sa.Text())))
    for name, target, column in (
        (
            "cf_sesiones_whatsapp_usuario_wialon",
            "usuarios_acceso_wialon",
            "id_usuario_acceso_wialon",
        ),
        ("cf_sesiones_whatsapp_cliente", "clientes", "id_cliente"),
    ):
        op.create_foreign_key(
            name, _SESSIONS, target, ["id_organizacion", column], ["id_organizacion", "id"]
        )
    op.create_check_constraint(
        op.f(_METHOD),
        _SESSIONS,
        "(metodo = 'lockus' AND id_usuario_acceso_wialon IS NULL AND id_cliente IS NULL "
        "AND unidades_visibles_wialon IS NULL) OR "
        "(metodo = 'wialon' AND id_usuario_acceso_wialon IS NOT NULL "
        "AND id_cliente IS NOT NULL "
        "AND unidades_visibles_wialon IS NOT NULL)",
    )
    op.drop_constraint(op.f(_ORIGIN), _CONSENT, type_="check")
    op.create_check_constraint(op.f(_ORIGIN), _CONSENT, f"origen IN ({_PREVIOUS}, 'wialon_login')")


def downgrade() -> None:
    # Wialon sessions cannot be interpreted as Lockus sessions by older code.
    op.execute(
        "UPDATE sesiones_whatsapp SET revocado_en = now() "
        "WHERE metodo = 'wialon' AND revocado_en IS NULL"
    )
    # Older workers treat every opt-in as permission for alerts. Preserve any
    # existing opt-in for alerts, and close the consent of chat-only contacts.
    op.execute(
        """
        WITH vigente AS (
            SELECT DISTINCT ON (id_organizacion, id_contacto)
                id_organizacion, id_contacto, origen
            FROM registros_consentimiento
            WHERE ocurrido_en <= now()
            ORDER BY id_organizacion, id_contacto, ocurrido_en DESC, id DESC
        ), general AS (
            SELECT DISTINCT ON (id_organizacion, id_contacto)
                id_organizacion, id_contacto, decision
            FROM registros_consentimiento
            WHERE origen <> 'wialon_login' AND ocurrido_en <= now()
            ORDER BY id_organizacion, id_contacto, ocurrido_en DESC, id DESC
        )
        INSERT INTO registros_consentimiento
            (id_organizacion, id_contacto, decision, origen, evidencia, ocurrido_en)
        SELECT vigente.id_organizacion, vigente.id_contacto,
            'opt_out', 'admin_import', 'Downgrade a4f103d7c82e', now()
        FROM vigente
        LEFT JOIN general USING (id_organizacion, id_contacto)
        WHERE vigente.origen = 'wialon_login' AND general.decision IS DISTINCT FROM 'opt_in'
        """
    )
    op.drop_constraint(op.f(_ORIGIN), _CONSENT, type_="check")
    # Keep append-only history while restricting any new rows to the previous origins.
    op.execute(
        f"ALTER TABLE {_CONSENT} ADD CONSTRAINT {_ORIGIN} CHECK (origen IN ({_PREVIOUS})) NOT VALID"
    )
    op.drop_constraint(op.f(_METHOD), _SESSIONS, type_="check")
    op.drop_constraint("cf_sesiones_whatsapp_usuario_wialon", _SESSIONS, type_="foreignkey")
    op.drop_constraint("cf_sesiones_whatsapp_cliente", _SESSIONS, type_="foreignkey")
    for column in ("unidades_visibles_wialon", "id_cliente", "id_usuario_acceso_wialon", "metodo"):
        op.drop_column(_SESSIONS, column)
