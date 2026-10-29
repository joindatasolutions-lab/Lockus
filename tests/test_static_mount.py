"""La SPA no absorbe rutas reservadas y no necesita una compilacion real."""

import importlib
from pathlib import Path

import httpx2
import pytest

from lockus.core.config import get_settings


@pytest.mark.anyio
async def test_static_mount(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "index.html").write_text('<div id="root"></div>', encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("test", encoding="utf-8")
    monkeypatch.setenv("STATIC_DIR", str(tmp_path))
    get_settings.cache_clear()
    import lockus.services.platform_api as platform_api

    importlib.reload(platform_api)
    try:
        transport = httpx2.ASGITransport(app=platform_api.app)
        async with httpx2.AsyncClient(transport=transport, base_url="https://test") as client:
            for path in ("/", "/clientes"):
                response = await client.get(path)
                assert response.status_code == 200
                assert "text/html" in response.headers["content-type"]
                assert response.headers["cache-control"] == "no-cache"
            asset = await client.get("/assets/app.js")
            assert asset.text == "test"
            assert "immutable" in asset.headers["cache-control"]
            for path in (
                "/api/v1/ruta-inexistente",
                "/webhooks/inexistente",
                "/internal/inexistente",
            ):
                response = await client.get(path)
                assert response.status_code == 404
                assert response.headers["content-type"].startswith("application/problem+json")
    finally:
        monkeypatch.delenv("STATIC_DIR")
        get_settings.cache_clear()
        importlib.reload(platform_api)


def test_missing_static_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STATIC_DIR", str(tmp_path / "missing"))
    get_settings.cache_clear()
    import lockus.services.platform_api as platform_api

    try:
        importlib.reload(platform_api)
        assert platform_api.app is not None
    finally:
        monkeypatch.delenv("STATIC_DIR")
        get_settings.cache_clear()
        importlib.reload(platform_api)
