"""Step E1-T4 image contract, checked as text without Docker or network access."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def dockerfile() -> str:
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    return re.sub(r"\\\n\s*", " ", re.sub(r"(?m)^\s*#.*$", "", text))


@pytest.fixture(scope="module")
def stages(dockerfile: str) -> tuple[str, str, str]:
    matches = re.findall(r"(?ms)^FROM ([^\n]+)\n(.*?)(?=^FROM |\Z)", dockerfile)
    assert [image for image, _ in matches] == [
        "node:24-slim AS web",
        "python:3.14-slim-trixie AS build",
        "python:3.14-slim-trixie",
    ]
    return matches[0][1], matches[1][1], matches[2][1]


def test_web_installs_workspace_before_copying_sources(stages: tuple[str, str, str]) -> None:
    web, _, _ = stages
    assert re.search(
        r"(?ms)^WORKDIR /app\n"
        r"RUN corepack enable\n"
        r"COPY pnpm-workspace\.yaml package\.json pnpm-lock\.yaml \./\n"
        r"COPY frontend/package\.json \./frontend/package\.json\n"
        r"RUN pnpm install --frozen-lockfile\n"
        r"COPY frontend/ \./frontend/\n",
        web,
    )


def test_web_build_is_conditional_with_empty_dist_fallback(stages: tuple[str, str, str]) -> None:
    web, _, _ = stages
    assert re.search(
        r"(?m)^RUN if \[ -f frontend/src/main\.tsx \]; then\s+"
        r"pnpm --filter lockus-web build;\s+"
        r"else\s+mkdir -p frontend/dist;\s+fi$",
        web,
    )
    assert len(re.findall(r"pnpm --filter lockus-web build", web)) == 1


def test_python_build_uses_pinned_uv_and_two_ordered_syncs(stages: tuple[str, str, str]) -> None:
    _, build, _ = stages
    assert re.search(
        r"(?m)^WORKDIR /app\n"
        r"COPY --from=ghcr\.io/astral-sh/uv:0\.13\.6 /uv /usr/local/bin/uv\n"
        r"COPY pyproject\.toml uv\.lock \./\n"
        r"RUN uv sync --frozen --no-dev --no-install-project\n"
        r"COPY src/ \./src/\n"
        r"RUN uv sync --frozen --no-dev --no-editable$",
        build,
    )
    assert len(re.findall(r"\buv sync\b", build)) == 2


@pytest.mark.parametrize(
    "instruction",
    [
        "WORKDIR /app",
        "COPY --from=build /app/.venv /app/.venv",
        "COPY alembic.ini ./alembic.ini",
        "COPY migrations/ ./migrations/",
        "COPY --from=web /app/frontend/dist /app/static",
        "ENV STATIC_DIR=/app/static",
        "ENV PYTHONUNBUFFERED=1",
        "ENV PATH=/app/.venv/bin:$PATH",
        "EXPOSE 8080",
        "ENV PORT=8080",
    ],
)
def test_runtime_contains_assets_and_environment(
    stages: tuple[str, str, str], instruction: str
) -> None:
    _, _, runtime = stages
    assert re.search(rf"(?m)^{re.escape(instruction)}$", runtime)


def test_runtime_creates_and_selects_non_root_user(stages: tuple[str, str, str]) -> None:
    _, _, runtime = stages
    assert re.search(r"(?m)^RUN groupadd --system lockus\s+&& useradd .* lockus$", runtime)
    assert "useradd --system --gid lockus --no-create-home lockus" in runtime
    assert re.findall(r"(?m)^USER (.+)$", runtime) == ["lockus"]
    assert runtime.index("useradd ") < runtime.index("USER lockus")


def test_runtime_starts_cli_with_service_selected_at_runtime(stages: tuple[str, str, str]) -> None:
    _, _, runtime = stages
    assert re.search(
        r'(?m)^ENTRYPOINT \[\s*"lockus"\s*,\s*"serve"\s*,\s*"--host"\s*,\s*"0\.0\.0\.0"\s*\]$',
        runtime,
    )
    assert not re.search(r"(?m)^CMD\b", runtime)
    assert "LOCKUS_SERVICE=" not in runtime
    assert "--service" not in runtime
    assert "gunicorn" not in runtime


def test_no_credential_literals_or_secret_files(dockerfile: str) -> None:
    assert not re.search(
        r"(?i)\b[\w]*(?:password|passwd|secret|token|api_key|credentials?)[\w]*\s*[= ]",
        dockerfile,
    )
    assert not re.search(r"(?i)\b(?:postgres(?:ql)?|https?)://[^\s/]+:[^\s/]+@", dockerfile)
    assert not re.search(
        r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|\bAKIA[A-Z0-9]{16}\b|\bsk-[\w-]{20,}",
        dockerfile,
    )
    assert not re.search(r"(?i)(?:credential_whatsapp\.env|(?<![\w.])\.env\b)", dockerfile)
    assert not re.search(r"(?m)^\s*(?:COPY|ADD)\s+\.\s", dockerfile)


def test_dockerfile_test_filename_is_unique() -> None:
    assert list((ROOT / "tests").rglob(Path(__file__).name)) == [Path(__file__).resolve()]
