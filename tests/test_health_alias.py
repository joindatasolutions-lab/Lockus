"""Contrato del alias de salud para los cuatro servicios."""

from collections.abc import Iterator

import httpx2
import pytest

from lockus.core.config import Settings, get_settings
from lockus.services.app_factory import SERVICES, create_app


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name in Settings.model_fields:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ENVIRONMENT", "test")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.mark.parametrize("service", SERVICES)
async def test_health_alias(service: str) -> None:
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=create_app(service)), base_url="https://test"
    ) as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": service}
