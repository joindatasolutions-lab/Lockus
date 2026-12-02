"""Validate the existing Windows/Git Bash development workflow."""

import re
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def read(name: str) -> str:
    text = (SCRIPTS / name).read_text(encoding="utf-8")
    return re.sub(r"(?m)^\s*#.*$", "", text)


def test_scripts_do_not_run_docker_locally() -> None:
    for path in SCRIPTS.glob("*.sh"):
        # Image repository URLs may contain "docker"; only commands are forbidden.
        assert not re.search(r"(?m)(?:^|[;&|])\s*(?:sudo\s+)?docker(?:\s|$)", read(path.name))


def test_database_compute_can_be_stopped_and_started() -> None:
    assert "--activation-policy=NEVER" in read("db_stop.sh")
    assert "--activation-policy=ALWAYS" in read("db_start.sh")
    for name in ("db_stop.sh", "db_start.sh"):
        assert '--project "$GCP_PROJECT_ID"' in read(name)
        assert '"$DB_INSTANCE"' in read(name)


def test_proxy_binds_to_loopback_only() -> None:
    text = read("proxy_up.sh")
    assert "PORT=54329" in text
    assert "--address 127.0.0.1" in text
    assert "--private-ip" not in text
    assert '"$CLOUDSQL_INSTANCE_CONNECTION_NAME"' in text
    assert "lockus-db-password" in text


def test_terraform_wrapper_uses_project_and_keeps_output_secret_free() -> None:
    text = read("tf.sh")
    assert "TF_VAR_project_id" in text
    assert "TF_VAR_region" in text
    assert "-chdir=infra/terraform" in text
    assert "output -raw cloudsql_instance_connection_name" in text
    assert "set -euo pipefail" in text


def test_application_database_smoke_is_read_only() -> None:
    text = read("smoke_db.sh")
    assert "default_transaction_read_only=on" in text
    assert "SELECT current_database()" in text
    assert not re.search(r"\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE|CREATE)\b", text)


def test_local_test_runner_isolated_from_application_database() -> None:
    text = read("test.ps1")
    assert "lockus_test@127.0.0.1:$testPort/lockus_test" in text
    assert "Start-Process -FilePath (Join-Path $pgBin 'postgres.exe')" in text
    assert "'-h', '127.0.0.1', '-p', \"$testPort\"" in text
    assert "pg_isready.exe" in text
    assert "Split-Path $resolvedCluster -Parent" in text
    assert "^test-postgres-[a-f0-9]{32}$" in text
    assert not re.search(r"(?im)^\s*(?:gcloud|terraform)\b", text)
    assert re.findall(r"(?im)\bGet-Content[^\r\n}]*", text) == [
        "Get-Content -LiteralPath $serverLog "
    ]
    assert "ReadAllText" not in text
