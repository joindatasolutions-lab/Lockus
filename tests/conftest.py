"""Arranque de pytest: primero el entorno (siempre con fakes), despues las fixtures de BD.

Los modulos de `lockus` se importan dentro de las fixtures para que este archivo funcione
desde el paso 1, antes de que exista casi todo el codigo.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest


def _dotenv_value(name: str) -> str | None:
    path = Path(".env")
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if text.startswith(f"{name}="):
            return text.split("=", 1)[1].strip().strip('"')
    return None


# Local: TEST_DATABASE_URL sale de .env (Cloud SQL dev via proxy). CI: viene del entorno del job.
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or _dotenv_value("TEST_DATABASE_URL") or ""

# Las pruebas nunca usan la base de desarrollo ni credenciales reales: se fuerzan los fakes
# aunque exista un .env local con otros valores (el entorno del proceso gana al archivo .env).
FORCED_ENV = {
    "ENVIRONMENT": "test",
    "DATABASE_URL": TEST_DATABASE_URL,
    "COOKIE_SECURE": "true",
    "PUBSUB_MODE": "fake",
    "WIALON_MODE": "fake",
    "WHATSAPP_PROVIDER": "fake",
    "AI_PROVIDER": "fake",
    "INTERNAL_AUTH_MODE": "shared_secret",
    "INTERNAL_DEV_TOKEN": "test-internal-token",
    "META_APP_SECRET": "test-app-secret",
    "META_WEBHOOK_VERIFY_TOKEN": "test-verify-token",
    "WIALON_TOKEN_MAIN": "test-wialon-token",
    "WIALON_WEBHOOK_KEY_MAIN": "test-wialon-key",
    "SENTRY_DSN": "",
}
os.environ.update(FORCED_ENV)


def _conninfo(url: str) -> str:
    return url.replace("postgresql+psycopg://", "postgresql://")


@pytest.fixture(scope="session")
def migrated_database() -> Iterator[str]:
    """Recrea el esquema public de lockus_test y aplica `alembic upgrade head` una vez."""
    import psycopg
    from alembic import command
    from alembic.config import Config

    assert TEST_DATABASE_URL, "defina TEST_DATABASE_URL (en .env tras `bash scripts/proxy_up.sh`)"
    is_test_db = TEST_DATABASE_URL.split("?")[0].rstrip("/").endswith("_test")
    assert is_test_db, "se niega a reiniciar una base que no termina en _test"
    is_local = "@127.0.0.1:" in TEST_DATABASE_URL or "@localhost:" in TEST_DATABASE_URL
    assert is_local, "las pruebas solo corren contra el proxy local o el servicio de CI"
    with psycopg.connect(_conninfo(TEST_DATABASE_URL), autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")
    command.upgrade(Config("alembic.ini"), "head")
    yield TEST_DATABASE_URL


@pytest.fixture
def clean_db(migrated_database: str) -> Iterator[str]:
    """Vacia todas las tablas (menos alembic_version) antes de cada prueba que la pida."""
    import psycopg

    with psycopg.connect(_conninfo(migrated_database), autocommit=True) as conn:
        rows = conn.execute(
            "SELECT tablename FROM pg_tables "
            "WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
        ).fetchall()
        names = [row[0] for row in rows]
        if names:
            quoted = ", ".join(f'"{name}"' for name in names)
            conn.execute(f"TRUNCATE {quoted} RESTART IDENTITY CASCADE")
    yield migrated_database
