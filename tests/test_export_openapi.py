"""El comando exporta el mismo contrato que sirve la API."""

import json
from pathlib import Path

from lockus.cli import main


def test_export_openapi(tmp_path: Path) -> None:
    output = tmp_path / "openapi.json"
    assert main(["export-openapi", "--out", str(output)]) == 0
    contract = json.loads(output.read_text(encoding="utf-8"))
    assert "/api/v1/auth/login" in contract["paths"]
    assert "/api/v1/auth/me" in contract["paths"]
