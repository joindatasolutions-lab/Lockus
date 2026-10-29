"""Fixtures locales de cola: PostgreSQL real, configuracion aislada y sin red."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, event

from lockus.core.config import Settings, get_settings
from lockus.db import session as db_session
from lockus.db.engine import build_engine
from lockus.queue import internal_auth
from lockus.queue.pubsub import get_publisher


@pytest.fixture
def queue_engine(clean_db: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="test",
        DATABASE_URL=clean_db,
        CLOUDSQL_INSTANCE_CONNECTION_NAME="",
        PUBSUB_MODE="fake",
        INTERNAL_AUTH_MODE="shared_secret",
        INTERNAL_DEV_TOKEN="test-internal-token",
    )
    engine = build_engine(settings)

    @event.listens_for(engine, "do_connect")
    def local_timeout(_dialect, _record, _args, parameters):
        parameters["connect_timeout"] = 10

    monkeypatch.setattr(db_session, "get_engine", lambda: engine)
    get_settings.cache_clear()
    get_publisher.cache_clear()
    yield engine
    engine.dispose()
    get_settings.cache_clear()
    get_publisher.cache_clear()


@pytest.fixture(autouse=True)
def no_certificate_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def denied():
        raise AssertionError("OIDC tests must inject certificate transport")

    monkeypatch.setattr(internal_auth, "get_certificate_cache", denied)
