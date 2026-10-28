"""Read-only connectivity check; does not require step 5 migrations."""

from urllib.parse import urlsplit

import psycopg
import pytest

from tests.conftest import TEST_DATABASE_URL, _conninfo


@pytest.mark.db
def test_isolated_local_postgresql_18_test_database() -> None:
    assert TEST_DATABASE_URL, "Run scripts/test.ps1 or set an isolated TEST_DATABASE_URL in CI."
    parsed = urlsplit(TEST_DATABASE_URL)
    database = parsed.path.lstrip("/")
    assert database.endswith("_test"), "Refusing a database whose name does not end in _test."
    assert parsed.hostname in {"127.0.0.1", "localhost"}, "Use the local proxy or CI service."
    try:
        with psycopg.connect(_conninfo(TEST_DATABASE_URL), connect_timeout=10) as conn:
            conn.execute("SET TRANSACTION READ ONLY")
            row = conn.execute(
                "SELECT current_setting('server_version_num')::int, current_database()"
            ).fetchone()
    except psycopg.Error:
        # Do not include connection parameters or credentials in test output.
        raise AssertionError("Cannot reach the isolated local PostgreSQL test database.") from None
    assert row is not None
    assert row[0] >= 180000
    assert row[1] == database
    assert row[1].endswith("_test")
