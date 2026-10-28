"""Descubrimiento automatico, entorno Alembic y readiness con PostgreSQL real."""

import importlib
import runpy
import shutil
import sys
import tempfile
import uuid
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import httpx2
import psycopg
import pytest
from alembic import command, context
from alembic.config import Config
from sqlalchemy import Column, Integer, MetaData, Table

from lockus.core import config as core_config
from lockus.core.config import Settings
from lockus.db.engine import build_engine
from lockus.db.models import import_submodules
from lockus.services import app_factory


def test_import_submodules_discovers_new_modules_and_packages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Hereda los permisos del directorio temporal tambien en Windows con token restringido.
    temporary_root = Path(tempfile.gettempdir()) / f"lockus-models-{uuid.uuid7()}"
    temporary_root.mkdir()
    package_name = "synthetic_models"
    try:
        package_dir = temporary_root / package_name
        nested_dir = package_dir / "nested"
        nested_dir.mkdir(parents=True)
        (package_dir / "__init__.py").write_text("", encoding="utf-8")
        (package_dir / "future_model.py").write_text("DISCOVERED = True\n", encoding="utf-8")
        (nested_dir / "__init__.py").write_text("", encoding="utf-8")
        (nested_dir / "another_model.py").write_text("DISCOVERED = True\n", encoding="utf-8")
        monkeypatch.syspath_prepend(str(temporary_root))
        package = importlib.import_module(package_name)
        import_submodules(package)
        assert sys.modules["synthetic_models.future_model"].DISCOVERED is True
        assert sys.modules["synthetic_models.nested.another_model"].DISCOVERED is True
    finally:
        for name in list(sys.modules):
            if name == package_name or name.startswith(package_name + "."):
                del sys.modules[name]
        shutil.rmtree(temporary_root)


def test_env_filters_partitions_and_version_and_compares_types(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = Config("alembic.ini")
    config.attributes["url"] = "postgresql+psycopg://synthetic@127.0.0.1:1/unused_test"
    configure = Mock()
    monkeypatch.setattr(context, "config", config, raising=False)
    monkeypatch.setattr(context, "is_offline_mode", lambda: True)
    monkeypatch.setattr(context, "configure", configure)
    monkeypatch.setattr(context, "begin_transaction", nullcontext)
    monkeypatch.setattr(context, "run_migrations", Mock())
    namespace = runpy.run_path("migrations/env.py")
    assert configure.call_args.kwargs["compare_type"] is True
    assert configure.call_args.kwargs["url"] == config.attributes["url"]
    include_object = namespace["include_object"]
    namespace["partition_tables"].add(("public", "synthetic_2026_10"))
    metadata = MetaData()
    for name, expected in [
        ("alembic_version", False),
        ("synthetic_2026_10", False),
        ("ordinary", True),
    ]:
        table = Table(name, metadata, Column("id", Integer))
        assert include_object(table, name, "table", True, None) is expected
        assert include_object(table.c.id, "id", "column", True, None) is True


@pytest.mark.db
def test_upgrade_idempotent_check_and_explicit_url(
    migrated_database: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = Config("alembic.ini")
    config.attributes["url"] = migrated_database
    settings = Mock(side_effect=AssertionError("Explicit url must override Settings"))
    monkeypatch.setattr(core_config, "get_settings", settings)
    command.upgrade(config, "head")
    command.upgrade(config, "head")
    command.check(config)
    settings.assert_not_called()


@pytest.mark.db
@pytest.mark.parametrize("state", ["head", "missing", "stale", "multiple"])
async def test_readiness_against_real_migration_version(
    clean_db: str, monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="test",
        DATABASE_URL=clean_db,
        CLOUDSQL_INSTANCE_CONNECTION_NAME="",
    )
    engine = build_engine(settings)
    monkeypatch.setattr(app_factory, "get_settings", lambda: settings)
    monkeypatch.setattr(app_factory, "get_engine", lambda: engine)
    conninfo = clean_db.replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(conninfo, autocommit=True) as conn:
        original = conn.execute("SELECT version_num FROM alembic_version").fetchone()
        assert original is not None
        try:
            if state == "missing":
                conn.execute("DELETE FROM alembic_version")
            elif state == "stale":
                conn.execute("UPDATE alembic_version SET version_num = 'synthetic_old'")
            elif state == "multiple":
                conn.execute("INSERT INTO alembic_version (version_num) VALUES ('synthetic_extra')")
            async with httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=app_factory.create_app("platform-api")),
                base_url="https://test",
            ) as client:
                response = await client.get("/readyz")
                health = await client.get("/healthz")
            assert health.status_code == 200
            assert response.status_code == (200 if state == "head" else 503)
            if state != "head":
                assert response.headers["content-type"] == "application/problem+json"
                assert response.json()["code"] == "migrations_pending"
        finally:
            engine.dispose()
            conn.execute("DELETE FROM alembic_version")
            conn.execute("INSERT INTO alembic_version (version_num) VALUES (%s)", original)
