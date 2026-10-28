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
            "INSERT INTO audit_log (action, detail) VALUES ('synthetic.action', %s) "
            "RETURNING id, action, detail, created_at",
            ('{"synthetic": true}',),
        ).fetchone()
        assert row is not None
        conn.commit()
        statement = (
            "UPDATE audit_log SET action = 'changed' WHERE id = %s"
            if operation == "UPDATE"
            else "DELETE FROM audit_log WHERE id = %s"
        )
        with pytest.raises(psycopg.errors.RestrictViolation) as error, conn.transaction():
            if allow_purge:
                conn.execute("SET LOCAL lockus.allow_purge = 'on'")
            conn.execute(sql.SQL(statement), (row[0],))
        assert error.value.sqlstate == "23001"
        assert error.value.diag.message_primary == "audit_log es append-only"
        assert (
            conn.execute(
                "SELECT id, action, detail, created_at FROM audit_log WHERE id = %s", (row[0],)
            ).fetchone()
            == row
        )
