import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import lockus
from lockus import cli

ROOT = Path(__file__).resolve().parent.parent


def _check_ignore(path: str) -> int:
    return subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT, check=False).returncode


def test_python_version() -> None:
    assert sys.version_info[:2] == (3, 14)


def test_version_constant_and_cli(capsys: pytest.CaptureFixture[str]) -> None:
    assert lockus.__version__ == "0.1.0"
    assert cli.main(["--version"]) == 0
    assert capsys.readouterr().out == "lockus 0.1.0\n"


def test_runtime_pins() -> None:
    assert (ROOT / ".python-version").read_text().strip() == "3.14"
    assert (ROOT / ".nvmrc").read_text().startswith("24.")


def test_pyproject_declares_script_and_excludes_blueprints() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["scripts"]["lockus"] == "lockus.cli:main"
    assert "blueprints" in data["tool"]["ruff"]["extend-exclude"]


def test_git_ignores_credentials_but_not_example() -> None:
    assert _check_ignore("credential_whatsapp.env") == 0
    assert _check_ignore(".env.example") == 1


def test_git_ignores_downloaded_tools() -> None:
    assert _check_ignore("tools/bin/terraform.exe") == 0
