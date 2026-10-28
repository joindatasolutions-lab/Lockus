"""App real de plataforma, BD aislada y sonda del contexto de tenant."""

from collections.abc import AsyncIterator, Iterator

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import event
from sqlalchemy.orm import Session

from lockus.api.deps import TenantScope
from lockus.api.router import include_discovered
from lockus.core.config import get_settings
from lockus.db.engine import get_engine
from lockus.services.app_factory import create_app
from tests.support.client import make_client


@pytest.fixture
def app(clean_db: str) -> Iterator[FastAPI]:
    get_settings.cache_clear()
    get_engine.cache_clear()
    engine = get_engine()

    @event.listens_for(engine, "do_connect")
    def local_connect_timeout(_dialect, _record, _arguments, parameters):
        # El arranque de un backend PostgreSQL en el sandbox Windows puede superar 2 s.
        # Este margen afecta solo a las pruebas; no cambia timeouts de produccion.
        parameters["connect_timeout"] = 10

    application = create_app("platform-api")
    include_discovered(application)

    @application.get("/api/v1/probe")
    def probe(context: TenantScope) -> dict[str, str]:
        return {"tenant_id": str(context.tenant_id)}

    yield application
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


@pytest.fixture
def db(app: FastAPI) -> Iterator[Session]:
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx2.AsyncClient]:
    async with make_client(app) as instance:
        yield instance
