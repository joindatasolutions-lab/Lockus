"""Cliente ASGI HTTPS y helpers de cookies/CSRF reutilizables."""

import httpx2
from fastapi import FastAPI

from lockus.db.models.core import User
from tests.support.factories import TEST_PASSWORD


def make_client(app: FastAPI) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="https://test")


def csrf_headers(client: httpx2.AsyncClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("lockus_csrf", "")}


async def login_as(
    client: httpx2.AsyncClient, user: User, password: str = TEST_PASSWORD
) -> httpx2.Response:
    response = await client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": password}
    )
    assert response.status_code == 200, response.text
    return response
