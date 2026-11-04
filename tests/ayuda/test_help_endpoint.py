"""Authenticated global help uses only the panel audience."""

import pytest
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.ayuda import HelpArticle
from lockus.services.platform_api import app
from tests.support.client import login_as, make_client
from tests.support.factories import make_user


@pytest.mark.db
@pytest.mark.parametrize("role", ["admin", "viewer", "super_admin", "operator"])
async def test_help_endpoint_roles_and_audience(clean_db, role):
    with Session(get_engine(), expire_on_commit=False) as db:
        user = make_user(db, role=role)
        for audience in ("contacto", "operador", "ambos"):
            db.add(
                HelpArticle(
                    title=f"Prueba {audience}",
                    body="Artículo sintético de pruebas.",
                    source="Fuente de prueba",
                    audience=audience,
                )
            )
        db.commit()
    async with make_client(app) as client:
        await login_as(client, user)
        response = await client.get("/api/v1/help", params={"q": "prueba"})
        assert response.status_code == (403 if role == "operator" else 200)
        if role == "operator":
            assert response.headers["content-type"].startswith("application/problem+json")
        else:
            assert {row["titulo"] for row in response.json()["items"]} == {
                "Prueba operador",
                "Prueba ambos",
            }
            for query in (" ", "x" * 301):
                invalid = await client.get("/api/v1/help", params={"q": query})
                assert invalid.status_code == 422
                assert invalid.headers["content-type"].startswith("application/problem+json")


@pytest.mark.db
async def test_help_without_session_returns_problem_401(clean_db):
    async with make_client(app) as client:
        response = await client.get("/api/v1/help?q=prueba")
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")
