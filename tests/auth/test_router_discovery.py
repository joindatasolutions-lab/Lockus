"""Las rutas de pasos futuros se incluyen sin registro manual."""

import importlib
import shutil
import sys
import tempfile
from pathlib import Path
from uuid import uuid7

from fastapi import FastAPI

from lockus.api.router import include_discovered
from tests.support.client import make_client


async def test_include_discovered(monkeypatch):
    temporary_root = Path(tempfile.gettempdir()) / f"lockus-routes-{uuid7()}"
    package = temporary_root / "synthetic_api"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "future_route.py").write_text(
        "from fastapi import APIRouter\nrouter = APIRouter()\n"
        '@router.get("/future")\ndef future():\n    return {"discovered": True}\n',
        encoding="utf-8",
    )
    (package / "helper.py").write_text("SYNTHETIC = True\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(temporary_root))
    try:
        app = FastAPI()
        include_discovered(app, importlib.import_module("synthetic_api"))
        async with make_client(app) as client:
            response = await client.get("/future")
        assert response.status_code == 200 and response.json() == {"discovered": True}
    finally:
        for name in list(sys.modules):
            if name == "synthetic_api" or name.startswith("synthetic_api."):
                del sys.modules[name]
        shutil.rmtree(temporary_root)


async def test_platform_api_mounts_discovered_routes():
    from lockus.services.platform_api import app

    assert "/api/v1/auth/login" in app.openapi()["paths"]
    assert "/api/v1/users/{user_id}/password" in app.openapi()["paths"]
