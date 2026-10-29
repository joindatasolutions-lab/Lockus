"""seed-dev no debe conectarse a bases remotas ni a bases de produccion."""

import pytest

from lockus.cli import _build_parser
from lockus.commands.seed import run, safe_database
from lockus.core.config import Settings


@pytest.mark.parametrize(
    ("environment", "url", "allowed"),
    [
        ("local", "postgresql+psycopg://u@127.0.0.1:54400/lockus_test", True),
        ("test", "postgresql+psycopg://u@127.0.0.1:54400/lockus_test", False),
        ("local", "postgresql+psycopg://u@127.0.0.1:54400/lockus", False),
        ("local", "postgresql+psycopg://u@remote/lockus_test", False),
        ("local", "postgresql+psycopg:///lockus_test?host=/cloudsql/project:region:db", False),
        ("local", "postgresql+psycopg://u@localhost/lockus_test?host=/cloudsql/x", False),
        ("local", "", False),
        ("local", "not-a-url", False),
    ],
)
def test_seed_destination(environment: str, url: str, allowed: bool) -> None:
    settings = Settings(_env_file=None, ENVIRONMENT=environment, DATABASE_URL=url)  # type: ignore[arg-type]
    assert safe_database(settings) is allowed


def test_seed_command_registered_and_refuses_test_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u@127.0.0.1:54400/lockus_test")
    args = _build_parser().parse_args(["seed-dev", "--reset"])
    assert args.handler is run
    assert args.handler(args) == 1
