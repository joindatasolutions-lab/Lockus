"""Contrato del nucleo contra PostgreSQL 18 real, creado mediante Alembic."""

import uuid
from datetime import timedelta

import psycopg
import pytest
from sqlalchemy import DateTime, inspect, select
from sqlalchemy.orm import Session

from lockus.core.config import Settings
from lockus.db import session as db_session
from lockus.db.base import Base
from lockus.db.engine import build_engine
from lockus.db.models.core import Tenant
from tests.support.schema_glossary import schema_columns, schema_names

pytestmark = pytest.mark.db

EXPECTED_COLUMNS = {
    table: " ".join(schema_columns(old)[1].values()) for old, table in schema_names("tabla").items()
}


def test_tables_columns_types_and_named_constraints(migrated_database: str) -> None:
    engine = build_engine(Settings(_env_file=None, DATABASE_URL=migrated_database))
    try:
        inspector = inspect(engine)
        assert {*EXPECTED_COLUMNS, "alembic_version"} <= set(inspector.get_table_names())
        for table, expected in EXPECTED_COLUMNS.items():
            columns = inspector.get_columns(table)
            assert {column["name"] for column in columns} == set(expected.split())
            for column in columns:
                if isinstance(column["type"], DateTime):
                    assert column["type"].timezone is True
                if column["name"] == "id":
                    assert column["type"].python_type is uuid.UUID
                    assert column["default"] == "uuidv7()"
            constraints = [
                inspector.get_pk_constraint(table),
                *inspector.get_foreign_keys(table),
                *inspector.get_unique_constraints(table),
                *inspector.get_check_constraints(table),
            ]
            assert all(constraint["name"] for constraint in constraints)
        users = {column["name"]: column for column in inspector.get_columns("usuarios")}
        assert users["id_organizacion"]["nullable"] is True
        assert users["contrasena_cifrada"]["nullable"] is True
        unique_keys = inspector.get_unique_constraints("usuarios")
        assert any(key["column_names"] == ["id_organizacion", "id"] for key in unique_keys)
        sessions = inspector.get_foreign_keys("sesiones")
        assert any(
            key["constrained_columns"] == ["id_usuario"]
            and key["options"].get("ondelete") == "CASCADE"
            for key in sessions
        )
    finally:
        engine.dispose()


def test_functional_partial_and_descending_indexes(migrated_database: str) -> None:
    expected = {
        "un_usuarios_correo": ("UNIQUE", "lower(correo)"),
        "un_sesiones_huella_credencial": ("UNIQUE", "(huella_credencial)"),
        "idx_sesiones_usuario_vigente": ("(id_usuario)", "WHERE (revocado_en IS NULL)"),
        "idx_intentos_acceso_correo": ("(correo_minusculas, intentado_en DESC)",),
        "idx_intentos_acceso_ip": ("(ip, intentado_en DESC)",),
        "idx_registros_auditoria_organizacion_creado": ("(id_organizacion, creado_en DESC)",),
        "idx_registros_auditoria_accion_creado": ("(accion, creado_en DESC)",),
    }
    with psycopg.connect(
        migrated_database.replace("postgresql+psycopg://", "postgresql://")
    ) as conn:
        indexes = dict(
            conn.execute("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname='public'")
        )
        for name, fragments in expected.items():
            assert all(fragment in indexes[name] for fragment in fragments)
        assert conn.execute(
            "SELECT extname FROM pg_extension WHERE extname='btree_gist'"
        ).fetchone()
        assert set(
            conn.execute(
                "SELECT proname FROM pg_proc WHERE proname IN "
                "('impedir_actualizacion_eliminacion', "
                "'impedir_actualizacion_eliminacion_salvo_purga')"
            ).fetchall()
        ) == {
            ("impedir_actualizacion_eliminacion",),
            ("impedir_actualizacion_eliminacion_salvo_purga",),
        }


@pytest.mark.parametrize(
    "role,with_tenant,valid",
    [
        ("admin", False, False),
        ("super_admin", True, False),
        ("unknown", True, False),
        ("super_admin", False, True),
        ("admin", True, True),
        ("operator", True, True),
        ("viewer", True, True),
    ],
)
def test_user_role_tenant_check(clean_db: str, role: str, with_tenant: bool, valid: bool) -> None:
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        tenant = conn.execute(
            "INSERT INTO organizaciones (identificador_url, nombre) "
            "VALUES ('synthetic', 'Test') RETURNING id"
        ).fetchone()
        assert tenant is not None
        statement = (
            "INSERT INTO usuarios "
            "(id_organizacion, correo, nombre_visible, huella_contrasena, rol) "
            "VALUES (%s, %s, %s, %s, %s)"
        )
        args = (
            tenant[0] if with_tenant else None,
            "synthetic@example.invalid",
            "Test",
            "synthetic-hash",
            role,
        )
        if valid:
            conn.execute(statement, args)
        else:
            with pytest.raises(psycopg.errors.CheckViolation) as error, conn.transaction():
                conn.execute(statement, args)
            assert error.value.sqlstate == "23514"


def test_email_case_insensitive_uniqueness(clean_db: str) -> None:
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        statement = (
            "INSERT INTO usuarios (correo, nombre_visible, huella_contrasena, rol) "
            "VALUES (%s, 'Test', 'synthetic-hash', 'super_admin')"
        )
        conn.execute(statement, ("Synthetic@example.invalid",))
        with pytest.raises(psycopg.errors.UniqueViolation) as error, conn.transaction():
            conn.execute(statement, ("synthetic@example.invalid",))
        assert error.value.sqlstate == "23505"


@pytest.mark.parametrize("slug,status", [("X", "active"), ("valid", "unknown")])
def test_tenant_checks(clean_db: str, slug: str, status: str) -> None:
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        with pytest.raises(psycopg.errors.CheckViolation) as error, conn.transaction():
            conn.execute(
                "INSERT INTO organizaciones (identificador_url, nombre, estado) "
                "VALUES (%s, 'Test', %s)",
                (slug, status),
            )
        assert error.value.sqlstate == "23514"


@pytest.mark.parametrize(
    "reason,minutes,valid",
    [
        ("short", 30, False),
        ("synthetic reason", 0, False),
        ("synthetic reason", 61, False),
        ("synthetic reason", 60, True),
    ],
)
def test_break_glass_checks(clean_db: str, reason: str, minutes: int, valid: bool) -> None:
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        statement = (
            "INSERT INTO permisos_emergencia "
            "(id_organizacion, id_usuario_beneficiario, motivo, vence_en) "
            "VALUES ((SELECT id FROM organizaciones LIMIT 1), "
            "(SELECT id FROM usuarios LIMIT 1), %s, now() + %s)"
        )
        conn.execute(
            "INSERT INTO organizaciones (identificador_url, nombre) VALUES ('synthetic', 'Test')"
        )
        conn.execute(
            "INSERT INTO usuarios (correo, nombre_visible, huella_contrasena, rol) "
            "VALUES ('synthetic@example.invalid', 'Test', 'synthetic-hash', 'super_admin')"
        )
        if valid:
            conn.execute(statement, (reason, timedelta(minutes=minutes)))
        else:
            with pytest.raises(psycopg.errors.CheckViolation) as error, conn.transaction():
                conn.execute(statement, (reason, timedelta(minutes=minutes)))
            assert error.value.sqlstate == "23514"


def test_uuid_defaults_utc_and_session_transactions(
    clean_db: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = build_engine(Settings(_env_file=None, DATABASE_URL=clean_db))
    monkeypatch.setattr(db_session, "get_engine", lambda: engine)
    try:
        with db_session.session_scope() as session:
            tenant = Tenant(slug="synthetic", name="Test")
            session.add(tenant)
            session.flush()
            assert tenant.id.version == 7
            assert tenant.created_at.utcoffset() == timedelta(0)
            assert tenant.status == "active" and tenant.test_mode is False
        with Session(engine) as session:
            assert session.scalar(select(Tenant.name)) == "Test"
        with pytest.raises(RuntimeError, match="rollback"), db_session.session_scope() as session:
            session.add(Tenant(slug="rolled-back", name="Rollback"))
            session.flush()
            raise RuntimeError("rollback")
        with Session(engine) as session:
            assert session.scalar(select(Tenant).where(Tenant.slug == "rolled-back")) is None
        with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
            row = conn.execute(
                "INSERT INTO organizaciones (identificador_url, nombre) "
                "VALUES ('server-default', 'Test') RETURNING id"
            ).fetchone()
            assert row is not None and row[0].version == 7
        assert set(EXPECTED_COLUMNS) <= set(Base.metadata.tables)
    finally:
        engine.dispose()
