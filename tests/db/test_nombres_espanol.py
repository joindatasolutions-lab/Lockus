"""Contrato fisico del glosario contra el catalogo real migrado a head."""

from collections.abc import Iterator

import psycopg
import pytest
from psycopg import sql

from tests.support.schema_glossary import schema_columns, schema_names

pytestmark = pytest.mark.db


@pytest.fixture
def connection(clean_db: str) -> Iterator[psycopg.Connection]:
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        yield conn


def test_exact_tables_and_columns(connection: psycopg.Connection) -> None:
    tables = schema_names("tabla")
    actual = {
        row[0]
        for row in connection.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
        )
    }
    # Permite tablas futuras ajenas al nucleo, pero ninguna tabla inglesa antigua.
    assert actual & (tables.keys() | set(tables.values())) == set(tables.values())
    for old_table, table in tables.items():
        _, columns = schema_columns(old_table)
        actual_columns = {
            row[0]
            for row in connection.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = %s",
                (table,),
            )
        }
        assert actual_columns == set(columns.values())
        assert not actual_columns & {old for old, new in columns.items() if old != new}


def test_exact_constraints_and_indexes(connection: psycopg.Connection) -> None:
    tables = list(schema_names("tabla").values())
    expected = set(schema_names("restriccion").values()) | set(schema_names("obligatorio").values())
    rows = connection.execute(
        "SELECT r.relname, c.conname, c.contype, pg_get_constraintdef(c.oid) "
        "FROM pg_constraint c JOIN pg_class r ON r.oid = c.conrelid "
        "JOIN pg_namespace n ON n.oid = r.relnamespace "
        "WHERE n.nspname = 'public' AND r.relname = ANY(%s)",
        (tables,),
    ).fetchall()
    assert {f"{table}.{name}" for table, name, _, _ in rows} == expected
    # Los indices de respaldo deben llevar exactamente el nombre de su PK/UNIQUE.
    backing = {name for _, name, kind, _ in rows if kind in ("p", "u")}
    actual_indexes = {
        row[0]
        for row in connection.execute(
            "SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND tablename = ANY(%s)",
            (tables,),
        )
    }
    assert actual_indexes == backing | set(schema_names("indice").values())
    # pg_get_constraintdef tambien debe reflejar las columnas nuevas en cada CHECK.
    _, columns = schema_columns("users")
    checks = {name: definition for _, name, kind, definition in rows if kind == "c"}
    for old in ("users.ck_users_role", "users.ck_users_role_tenant"):
        name = schema_names("restriccion")[old].split(".")[1]
        assert columns["role"] in checks[name]
    tenant_check = schema_names("restriccion")["users.ck_users_role_tenant"].split(".")[1]
    assert columns["tenant_id"] in checks[tenant_check]


def test_conversation_memory_boundary_is_nullable_timestamptz(
    connection: psycopg.Connection,
) -> None:
    column = connection.execute(
        "SELECT data_type, is_nullable, column_default FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = 'conversaciones' "
        "AND column_name = 'memoria_desde'"
    ).fetchone()
    assert column == ("timestamp with time zone", "YES", None)


def test_exact_triggers_functions_and_binding(connection: psycopg.Connection) -> None:
    expected_functions = set(schema_names("funcion").values())
    # Se excluyen objetos pertenecientes a extensiones (btree_gist).
    functions = dict(
        connection.execute(
            "SELECT p.proname, p.prosrc FROM pg_proc p "
            "JOIN pg_namespace n ON n.oid = p.pronamespace "
            "WHERE n.nspname = 'public' AND NOT EXISTS "
            "(SELECT 1 FROM pg_depend d WHERE d.classid = 'pg_proc'::regclass "
            "AND d.objid = p.oid AND d.deptype = 'e')"
        )
    )
    assert set(functions) == expected_functions
    assert all("TG_TABLE_NAME" in body for body in functions.values())
    triggers = connection.execute(
        "SELECT t.tgname, r.relname, p.proname FROM pg_trigger t "
        "JOIN pg_class r ON r.oid = t.tgrelid JOIN pg_proc p ON p.oid = t.tgfoid "
        "JOIN pg_namespace n ON n.oid = r.relnamespace "
        "WHERE n.nspname = 'public' AND r.relname = ANY(%s) AND NOT t.tgisinternal",
        (list(schema_names("tabla").values()),),
    ).fetchall()
    expected_tables = {
        schema_names("trigger")["trg_audit_log_append_only"]: schema_names("tabla")["audit_log"],
        schema_names("trigger")["trg_consent_append_only"]: schema_names("tabla")[
            "consent_records"
        ],
        schema_names("trigger")["trg_usage_events_append_only"]: schema_names("tabla")[
            "usage_events"
        ],
        schema_names("trigger")["trg_ai_tool_executions_append_only"]: schema_names("tabla")[
            "ai_tool_executions"
        ],
    }
    assert {name: table for name, table, _ in triggers} == expected_tables
    mutable_access_tables = {
        schema_names("tabla")[key]
        for key in ("whatsapp_credentials", "whatsapp_sessions", "whatsapp_access_states")
    }
    assert not mutable_access_tables & {table for _, table, _ in triggers}
    for name, _, function in triggers:
        key = (
            "forbid_update_delete_unless_purge"
            if name
            in (
                schema_names("trigger")["trg_usage_events_append_only"],
                schema_names("trigger")["trg_ai_tool_executions_append_only"],
            )
            else "forbid_update_delete"
        )
        assert function == schema_names("funcion")[key]


@pytest.mark.parametrize("operation", ["UPDATE", "DELETE"])
@pytest.mark.parametrize("allow_purge", [False, True])
def test_append_only_sqlstate_and_translated_message(
    connection: psycopg.Connection, operation: str, allow_purge: bool
) -> None:
    table, columns = schema_columns("audit_log")
    connection.execute(
        sql.SQL("INSERT INTO {} ({}) VALUES (%s)").format(
            sql.Identifier(table), sql.Identifier(columns["action"])
        ),
        ("authz.denied",),
    )
    statement = (
        sql.SQL("UPDATE {} SET {} = %s").format(
            sql.Identifier(table), sql.Identifier(columns["action"])
        )
        if operation == "UPDATE"
        else sql.SQL("DELETE FROM {}").format(sql.Identifier(table))
    )
    with pytest.raises(psycopg.errors.RestrictViolation) as error, connection.transaction():
        if allow_purge:
            connection.execute("SET LOCAL lockus.allow_purge = 'on'")
        connection.execute(statement, ("changed",) if operation == "UPDATE" else None)
    assert error.value.sqlstate == "23001"
    assert error.value.diag.message_primary == f"{table} es append-only"


@pytest.mark.parametrize(
    "role,with_tenant,old_constraint",
    [
        ("unknown", True, "users.ck_users_role"),
        ("admin", False, "users.ck_users_role_tenant"),
        ("super_admin", True, "users.ck_users_role_tenant"),
    ],
)
def test_role_tenant_checks_sqlstate_and_names(
    connection: psycopg.Connection, role: str, with_tenant: bool, old_constraint: str
) -> None:
    table, columns = schema_columns("tenants")
    tenant = connection.execute(
        sql.SQL("INSERT INTO {} ({}, {}) VALUES (%s, %s) RETURNING {}").format(
            *map(sql.Identifier, (table, columns["slug"], columns["name"], columns["id"]))
        ),
        ("synthetic", "Synthetic tenant"),
    ).fetchone()
    assert tenant is not None
    table, columns = schema_columns("users")
    fields = [
        columns[key] for key in ("tenant_id", "email", "display_name", "password_hash", "role")
    ]
    with pytest.raises(psycopg.errors.CheckViolation) as error, connection.transaction():
        connection.execute(
            sql.SQL("INSERT INTO {} ({}) VALUES (%s, %s, %s, %s, %s)").format(
                sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, fields))
            ),
            (tenant[0] if with_tenant else None, "synthetic@example.invalid", "Test", "hash", role),
        )
    assert error.value.sqlstate == "23514"
    assert (
        error.value.diag.constraint_name
        == schema_names("restriccion")[old_constraint].split(".")[1]
    )
