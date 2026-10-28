"""Presupuesto compartido con Terraform; no replica los limites del JSON."""

import json
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal
from pathlib import Path
from typing import TypedDict, cast

DEFAULT_CONFIG = Path(__file__).resolve().parents[3] / "infra" / "connection_budget.json"


class CloudSQLBudget(TypedDict):
    tier: str
    max_connections: int
    ratio: float
    reserve: int


class ServiceBudget(TypedDict):
    max_instances: int
    pool_size_max: int
    concurrency: int


class BudgetConfig(TypedDict):
    cloudsql: CloudSQLBudget
    services: dict[str, ServiceBudget]


@dataclass(frozen=True)
class BudgetReport:
    total: int
    allowed: int
    per_service: dict[str, int]


class ConnectionBudgetExceeded(ValueError):
    """La escala o la concurrencia configuradas exceden el presupuesto."""


def load_config(path: Path = DEFAULT_CONFIG) -> BudgetConfig:
    return cast(BudgetConfig, json.loads(path.read_text(encoding="utf-8")))


def evaluate(config: BudgetConfig | None = None) -> BudgetReport:
    budget = load_config() if config is None else config
    cloudsql = budget["cloudsql"]
    allowed = (
        int(
            (Decimal(str(cloudsql["ratio"])) * cloudsql["max_connections"]).to_integral_value(
                rounding=ROUND_FLOOR
            )
        )
        - cloudsql["reserve"]
    )
    per_service: dict[str, int] = {}
    for name, service in budget["services"].items():
        if service["concurrency"] > 4 * service["pool_size_max"]:
            raise ConnectionBudgetExceeded(f"{name}: concurrency > 4 * pool_size_max")
        per_service[name] = service["max_instances"] * service["pool_size_max"]
    report = BudgetReport(sum(per_service.values()), allowed, per_service)
    if report.total > report.allowed:
        raise ConnectionBudgetExceeded(f"Conexiones {report.total} > {report.allowed}")
    return report
