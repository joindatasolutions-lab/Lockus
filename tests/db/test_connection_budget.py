"""El JSON compartido limita conexiones y concurrencia; el engine respeta el pool."""

from copy import deepcopy
from decimal import ROUND_FLOOR, Decimal
from unittest.mock import Mock

import pytest
from sqlalchemy import URL
from sqlalchemy.pool import QueuePool

from lockus.core.config import Settings
from lockus.db import engine
from lockus.db.connection_budget import ConnectionBudgetExceeded, evaluate, load_config


def test_committed_budget() -> None:
    config = load_config()
    report = evaluate()
    expected = {
        name: service["max_instances"] * service["pool_size_max"]
        for name, service in config["services"].items()
    }
    cloudsql = config["cloudsql"]
    assert report.per_service == expected
    assert report.total == sum(expected.values()) <= report.allowed
    assert (
        report.allowed
        == int(
            (Decimal(str(cloudsql["ratio"])) * cloudsql["max_connections"]).to_integral_value(
                rounding=ROUND_FLOOR
            )
        )
        - cloudsql["reserve"]
    )


def test_reject_excess_instances() -> None:
    config = deepcopy(load_config())
    allowed = evaluate(config).allowed
    service = next(iter(config["services"].values()))
    service["max_instances"] = allowed // service["pool_size_max"] + 1
    with pytest.raises(ConnectionBudgetExceeded, match="Conexiones"):
        evaluate(config)


def test_concurrency_boundary() -> None:
    config = deepcopy(load_config())
    service = next(iter(config["services"].values()))
    service["concurrency"] = 4 * service["pool_size_max"]
    evaluate(config)
    service["concurrency"] += 1
    with pytest.raises(ConnectionBudgetExceeded, match="concurrency"):
        evaluate(config)


def test_fractional_allowance_rounds_down() -> None:
    config = deepcopy(load_config())
    config["cloudsql"].update(max_connections=51, ratio=0.7)
    assert evaluate(config).allowed == 25


def test_engine_pool_and_connection_options(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(
        _env_file=None,
        DATABASE_URL="postgresql+psycopg://synthetic@127.0.0.1:1/engine_test",
        CLOUDSQL_INSTANCE_CONNECTION_NAME="",
        DB_POOL_SIZE_MAX=2,
        DB_POOL_TIMEOUT_SECONDS=7,
    )
    db_engine = engine.build_engine(settings)
    try:
        assert isinstance(db_engine.pool, QueuePool)
        assert db_engine.pool.size() == settings.DB_POOL_SIZE_MAX
        assert db_engine.pool.timeout() == settings.DB_POOL_TIMEOUT_SECONDS
        assert db_engine.pool._max_overflow == 0
        assert db_engine.pool._pre_ping is True
        assert db_engine.hide_parameters is True
    finally:
        db_engine.dispose()
    create_engine = Mock()
    monkeypatch.setattr(engine, "create_engine", create_engine)
    engine.build_engine(settings)
    assert create_engine.call_args.kwargs["connect_args"] == {
        "connect_timeout": 2,
        "options": "-c timezone=UTC",
    }


def test_database_url_wins_over_cloudsql_socket() -> None:
    url = "postgresql+psycopg://proxy@127.0.0.1:54329/lockus_test"
    settings = Settings(
        _env_file=None,
        DATABASE_URL=url,
        CLOUDSQL_INSTANCE_CONNECTION_NAME="synthetic:region:instance",
    )
    assert engine.database_url(settings) == url


def test_socket_url_escapes_credentials_without_database_url() -> None:
    settings = Settings(
        _env_file=None,
        DATABASE_URL="",
        CLOUDSQL_INSTANCE_CONNECTION_NAME="synthetic:region:instance",
        DB_USER="synthetic",
        DB_PASSWORD="synthetic@:/%",
        DB_NAME="socket_test",
    )
    url = engine.database_url(settings)
    assert isinstance(url, URL)
    assert url.drivername == "postgresql+psycopg"
    assert url.username == settings.DB_USER
    assert url.password == settings.DB_PASSWORD
    assert url.database == settings.DB_NAME
    assert url.host is None
    assert url.query == {"host": "/cloudsql/synthetic:region:instance"}


def test_missing_database_configuration() -> None:
    with pytest.raises(ValueError, match="no esta configurada"):
        engine.database_url(
            Settings(_env_file=None, DATABASE_URL="", CLOUDSQL_INSTANCE_CONNECTION_NAME="")
        )
