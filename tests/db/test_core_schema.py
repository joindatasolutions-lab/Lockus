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

pytestmark = pytest.mark.db

EXPECTED_COLUMNS = {
    "tenants": "id slug name status test_mode meta_waba_id meta_phone_number_id "
    "default_timezone created_at updated_at",
    "users": "id tenant_id email display_name password_hash password_encrypted role "
    "is_active can_use_test_mode "
    "must_change_password last_login_at created_at updated_at",
    "sessions": "id user_id tenant_id token_hash csrf_hash created_at last_seen_at "
    "idle_expires_at absolute_expires_at revoked_at ip user_agent",
    "login_attempts": "id email_lower ip succeeded attempted_at",
    "audit_log": "id tenant_id actor_user_id actor_role action entity_type entity_id "
    "request_id ip detail created_at",
    "system_settings": "key value updated_by updated_at",
    "break_glass_grants": "id tenant_id granted_to_user_id reason created_at expires_at revoked_at",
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
        users = {column["name"]: column for column in inspector.get_columns("users")}
        assert users["tenant_id"]["nullable"] is True
        assert users["password_encrypted"]["nullable"] is True
        unique_keys = inspector.get_unique_constraints("users")
        assert any(key["column_names"] == ["tenant_id", "id"] for key in unique_keys)
        sessions = inspector.get_foreign_keys("sessions")
        assert any(
            key["constrained_columns"] == ["user_id"]
            and key["options"].get("ondelete") == "CASCADE"
            for key in sessions
        )
    finally:
        engine.dispose()


def test_functional_partial_and_descending_indexes(migrated_database: str) -> None:
    expected = {
        "uq_users_email": ("UNIQUE", "lower(email)"),
        "uq_sessions_token_hash": ("UNIQUE", "(token_hash)"),
        "ix_sessions_user_active": ("(user_id)", "WHERE (revoked_at IS NULL)"),
        "ix_login_attempts_email": ("(email_lower, attempted_at DESC)",),
        "ix_login_attempts_ip": ("(ip, attempted_at DESC)",),
        "ix_audit_tenant_created": ("(tenant_id, created_at DESC)",),
        "ix_audit_action_created": ("(action, created_at DESC)",),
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
                "('forbid_update_delete', 'forbid_update_delete_unless_purge')"
            ).fetchall()
        ) == {("forbid_update_delete",), ("forbid_update_delete_unless_purge",)}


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
            "INSERT INTO tenants (slug, name) VALUES ('synthetic', 'Test') RETURNING id"
        ).fetchone()
        assert tenant is not None
        statement = (
            "INSERT INTO users (tenant_id, email, display_name, password_hash, role) "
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
            "INSERT INTO users (email, display_name, password_hash, role) "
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
                "INSERT INTO tenants (slug, name, status) VALUES (%s, 'Test', %s)", (slug, status)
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
            "INSERT INTO break_glass_grants (tenant_id, granted_to_user_id, reason, expires_at) "
            "VALUES ((SELECT id FROM tenants LIMIT 1), "
            "(SELECT id FROM users LIMIT 1), %s, now() + %s)"
        )
        conn.execute("INSERT INTO tenants (slug, name) VALUES ('synthetic', 'Test')")
        conn.execute(
            "INSERT INTO users (email, display_name, password_hash, role) "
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
                "INSERT INTO tenants (slug, name) VALUES ('server-default', 'Test') RETURNING id"
            ).fetchone()
            assert row is not None and row[0].version == 7
        assert set(EXPECTED_COLUMNS) <= set(Base.metadata.tables)
    finally:
        engine.dispose()
