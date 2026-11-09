"""Fixtures de credenciales: API real, datos sinteticos y PostgreSQL de pruebas."""

from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy.orm import Session

from lockus.api.router import include_discovered
from lockus.core.config import get_settings
from lockus.db.engine import get_engine
from lockus.db.models.core import Tenant, User
from lockus.db.models.customers import ConsentRecord, Contact
from lockus.security.rbac import TenantContext
from lockus.services.app_factory import create_app
from tests.support.client import make_client
from tests.support.factories import make_tenant, make_user


@pytest.fixture
def app(clean_db: str) -> Iterator[FastAPI]:
    get_settings.cache_clear()
    get_engine.cache_clear()
    engine = get_engine()
    application = create_app("platform-api")
    include_discovered(application)
    yield application
    engine.dispose()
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


@dataclass
class AccessWorld:
    tenant: Tenant
    actor: User
    contact: Contact
    context: TenantContext


@pytest.fixture
def access_world(db: Session) -> AccessWorld:
    tenant = make_tenant(db)
    actor = make_user(db, tenant, role="admin")
    contact = Contact(tenant_id=tenant.id, full_name="Ana Maria Lopez", phone_e164="+5215512345678")
    db.add(contact)
    db.flush()
    db.add(
        ConsentRecord(
            tenant_id=tenant.id,
            contact_id=contact.id,
            decision="opt_in",
            source="admin_import",
            occurred_at=datetime.now(UTC),
            recorded_by=actor.id,
        )
    )
    db.commit()
    return AccessWorld(tenant, actor, contact, TenantContext(tenant.id))
