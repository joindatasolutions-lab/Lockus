"""Blueprint step 3 invariants checked without GCP credentials or an HCL parser."""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TF = ROOT / "infra" / "terraform"


def read(name: str) -> str:
    text = (TF / name).read_text(encoding="utf-8")
    return re.sub(r"(?m)^\s*#.*$", "", text)


def test_single_environment_and_isolated_project() -> None:
    text = read("variables.tf")
    assert "var.environment" not in text
    assert re.search(r'!contains\([^\n]+"flora-471805"', text)
    assert '"unset-project"' in text
    assert 'backend "local"' in read("versions.tf")


def test_connection_budget_drives_all_four_services() -> None:
    budget = json.loads((ROOT / "infra" / "connection_budget.json").read_text())
    assert set(budget["services"]) == {
        "platform-api",
        "integration-ingress",
        "event-worker",
        "messaging-worker",
    }
    total = sum(s["max_instances"] * s["pool_size_max"] for s in budget["services"].values())
    sql = budget["cloudsql"]
    assert total <= int(sql["max_connections"] * sql["ratio"]) - sql["reserve"]
    assert 'jsondecode(file("${path.module}/../connection_budget.json"))' in read("variables.tf")
    text = read("run.tf")
    assert re.search(r"for_each\s*=\s*local.connection_budget.services", text)
    assert re.search(r"max_instance_count\s*=\s*each.value.max_instances", text)
    assert re.search(r"max_instance_request_concurrency\s*=\s*each.value.concurrency", text)
    always_on = re.search(r"always_on_services\s*=\s*\[([^\]]*)\]", text)
    assert always_on is not None
    always_on_services = re.findall(r'"([^"]+)"', always_on.group(1))
    # La ruta del chat de WhatsApp no tolera arranques en frio: los servicios de esa ruta
    # quedan siempre encendidos; el resto escala a cero.
    assert always_on_services
    assert set(always_on_services) <= set(budget["services"])
    assert re.search(
        r"min_instance_count\s*=\s*contains\(local\.always_on_services,\s*each\.key\)\s*\?\s*1\s*:\s*0",
        text,
    )


def test_run_private_and_preserves_cli_deployment() -> None:
    text = read("run.tf")
    assert re.search(r'name\s*=\s*"\$\{local.prefix\}-\$\{each.key\}"', text)
    assert "template[0].containers[0].image" in text
    assert "template[0].containers[0].env" in text
    assert "ignore_changes" in text
    assert "data.google_compute_default_service_account.runtime.email" in text
    combined = "\n".join(read(p.name) for p in TF.glob("*.tf"))
    assert not re.search(r'"all(?:Users|AuthenticatedUsers)"', combined)
    assert not re.search(r"invoker_iam_disabled\s*=\s*true", combined)


def test_cloudsql_18_proxy_only_single_application_database() -> None:
    text = read("sql.tf")
    for property_name, value in {
        "database_version": '"POSTGRES_18"',
        "edition": '"ENTERPRISE"',
        "availability_type": 'var.db_high_availability ? "REGIONAL" : "ZONAL"',
        "ipv4_enabled": "true",
        "connector_enforcement": '"REQUIRED"',
        "deletion_protection": "true",
        "tier": "var.db_tier",
    }.items():
        assert re.search(rf"\b{property_name}\s*=\s*{re.escape(value)}", text)
    assert not re.search(r"\bauthorized_networks\s*\{", text)
    assert re.search(r"point_in_time_recovery_enabled\s*=\s*true", text)
    assert re.search(r"backup_configuration\s*\{\s*enabled\s*=\s*true", text)
    assert re.search(r'resource "google_sql_database" "application"\s*\{', text)
    assert len(re.findall(r'resource "google_sql_database"\s+"', text)) == 1
    assert re.search(r'name\s*=\s*"lockus"', text)
    assert "lockus_test" not in text
    assert re.search(r'name\s*=\s*"lockus_app"', text)
    assert "local.connection_budget.cloudsql.max_connections" in text
    assert 'default     = "db-g1-small"' in read("variables.tf")
    assert "db-custom-1-3840" in read("variables.tf")


def test_generated_password_only_and_no_secret_outputs() -> None:
    sql = read("sql.tf")
    assert 'resource "random_password" "database"' in sql
    assert re.search(r"special\s*=\s*false", sql)
    assert re.search(r"password\s*=\s*random_password.database.result", sql)
    secrets = read("secrets.tf")
    assert 'secret_id = "${local.prefix}-db-password"' in secrets
    assert re.search(r"secret_data\s*=\s*random_password.database.result", secrets)
    for path in TF.glob("*.tf"):
        assert not re.search(
            r'(?im)^\s*(?:password|secret_data|access_token|credentials)\s*=\s*"',
            read(path.name),
        ), path.name
    outputs = read("outputs.tf")
    assert not re.search(r"random_password|secret_data|\.password\b", outputs)
    assert 'output "cloudsql_instance_connection_name"' in outputs


def test_runtime_permissions_and_image_repository() -> None:
    secrets = read("secrets.tf")
    for role in (
        "roles/secretmanager.secretAccessor",
        "roles/cloudsql.client",
        "roles/run.builder",
    ):
        assert f'"{role}"' in secrets
    assert 'resource "google_secret_manager_secret_iam_member"' in secrets
    assert re.search(r'repository_id\s*=\s*"lockus"', read("artifact.tf"))
    assert re.search(r'format\s*=\s*"DOCKER"', read("artifact.tf"))


@pytest.mark.parametrize(
    "topic",
    ["lockus-inbound-events", "lockus-outbound-events", "lockus-inbound-raw", "lockus-dlq"],
)
def test_required_pubsub_topics(topic: str) -> None:
    assert f'"{topic}"' in read("pubsub.tf")


def test_required_apis() -> None:
    text = read("apis.tf")
    for api in (
        "run",
        "sqladmin",
        "cloudbuild",
        "artifactregistry",
        "secretmanager",
        "pubsub",
        "cloudscheduler",
        "iam",
        "serviceusage",
        "cloudresourcemanager",
        "compute",
    ):
        assert f'"{api}.googleapis.com"' in text
    assert re.search(r"disable_on_destroy\s*=\s*false", text)


def test_scheduler_sweeps_use_oidc_and_invoker() -> None:
    text = read("scheduler.tf")
    jobs = re.findall(r'^\s+([a-z-]+)\s*=\s*\{\s*service\s*=\s*"([^"]+)"', text, re.M)
    expected_jobs = {
        "requeue-stale-inbox": "event-worker",
        "requeue-stale-outbox": "messaging-worker",
        "requeue-stale-sending": "messaging-worker",
        "purge-whatsapp-access": "messaging-worker",
        "rollup-usage": "event-worker",
        "ensure-partitions": "event-worker",
        "silence-check": "event-worker",
        "retention": "event-worker",
    }
    assert dict(jobs) == expected_jobs
    assert len(jobs) == len(expected_jobs)
    assert 'resource "google_cloud_scheduler_job" "sweeps"' in text
    assert "for_each  = local.sweep_jobs" in text
    assert "/internal/sweeps/${each.key}" in text
    assert "oidc_token {" in text
    assert "google_service_account.scheduler.email" in text
    assert '"roles/run.invoker"' in text


def test_alerts_and_budget() -> None:
    alerts = read("alerts.tf")
    for name in ("webhook_latency", "wialon_silence", "dlq", "server_errors", "uptime"):
        assert f'resource "google_monitoring_alert_policy" "{name}"' in alerts
    assert 'resource "google_monitoring_uptime_check_config" "readyz"' in alerts
    assert 'path         = "/readyz"' in alerts
    assert "service_agent_authentication {" in alerts
    assert 'type = "OIDC_TOKEN"' in alerts
    assert '"roles/run.invoker"' in alerts
    assert "var.notification_channel_id" in alerts
    budget = read("budget.tf")
    assert 'resource "google_billing_budget"' in budget
    assert "var.billing_account_id" in budget
    assert "var.budget_amount" in budget
    assert len(re.findall(r"threshold_percent\s*=", budget)) >= 3
