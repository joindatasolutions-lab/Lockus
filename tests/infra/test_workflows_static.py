import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"


def test_deploy_is_manual_protected_and_uses_workload_identity() -> None:
    text = (WORKFLOWS / "deploy.yml").read_text(encoding="utf-8")
    assert re.search(r"(?m)^\s+workflow_dispatch:\s*$", text)
    assert re.search(r"(?m)^\s+environment:\s+\S+", text)
    assert "id-token: write" in text
    assert "google-github-actions/auth@" in text
    assert "workload_identity_provider:" in text
    assert "credentials_json" not in text
    assert text.index("uv run alembic upgrade head") < text.index("bash scripts/deploy.sh")


def test_ci_runs_gate_in_order_with_postgres() -> None:
    text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    assert "image: postgres:18.6" in text
    commands = re.findall(r"(?m)^\s*- run: (.+)$", text)
    assert commands == [
        "uv sync --frozen",
        "uv run ruff check .",
        "uv run ruff format --check .",
        "uv run mypy src",
        "uv run pytest --cov",
        "pnpm install --frozen-lockfile",
        "pnpm web:lint",
        "pnpm web:typecheck",
        "pnpm web:test",
    ]
