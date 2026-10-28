"""La auditoria es inmutable incluso con el permiso de purga de otras tablas."""

import psycopg
import pytest
from psycopg import sql

pytestmark = pytest.mark.db


@pytest.mark.parametrize("operation", ["UPDATE", "DELETE"])
@pytest.mark.parametrize("allow_purge", [False, True])
def test_audit_log_is_always_append_only(clean_db: str, operation: str, allow_purge: bool) -> None:
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        row = conn.execute(
            "INSERT INTO registros_auditoria (accion, detalle) VALUES ('synthetic.action', %s) "
            "RETURNING id, accion, detalle, creado_en",
            ('{"synthetic": true}',),
        ).fetchone()
        assert row is not None
        conn.commit()
        statement = (
            "UPDATE registros_auditoria SET accion = 'changed' WHERE id = %s"
            if operation == "UPDATE"
            else "DELETE FROM registros_auditoria WHERE id = %s"
        )
        with pytest.raises(psycopg.errors.RestrictViolation) as error, conn.transaction():
            if allow_purge:
                conn.execute("SET LOCAL lockus.allow_purge = 'on'")
            conn.execute(sql.SQL(statement), (row[0],))
        assert error.value.sqlstate == "23001"
        assert error.value.diag.message_primary == "registros_auditoria es append-only"
        assert (
            conn.execute(
                "SELECT id, accion, detalle, creado_en FROM registros_auditoria WHERE id = %s",
                (row[0],),
            ).fetchone()
            == row
        )
