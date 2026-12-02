"""App real y datos sinteticos del dominio, en PostgreSQL temporal."""

from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import event
from sqlalchemy.orm import Session

from lockus.api.router import include_discovered
from lockus.core.config import get_settings
from lockus.db.engine import get_engine
from lockus.db.models.core import Tenant, User
from lockus.db.models.customers import Contact, Customer, CustomerContact, UnitCustomerAssignment
from lockus.db.models.wialon import Unit, WialonIntegration
from lockus.services.app_factory import create_app
from tests.support.client import make_client
from tests.support.factories import make_tenant, make_user


@pytest.fixture
def app(clean_db: str) -> Iterator[FastAPI]:
    get_settings.cache_clear()
    get_engine.cache_clear()
    engine = get_engine()

    @event.listens_for(engine, "do_connect")
    def local_connect_timeout(_dialect, _record, _arguments, parameters):
        parameters["connect_timeout"] = 10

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
class World:
    tenant: Tenant
    actor: User
    customer: Customer
    contact: Contact
    integration: WialonIntegration
    unit: Unit
    assignment: UnitCustomerAssignment


def make_world(db: Session) -> World:
    tenant = make_tenant(db)
    actor = make_user(db, tenant, role="admin")
    customer = Customer(tenant_id=tenant.id, name="Synthetic customer")
    contact = Contact(
        tenant_id=tenant.id, full_name="Synthetic contact", phone_e164="+5215512345678"
    )
    integration = WialonIntegration(
        tenant_id=tenant.id,
        name="Synthetic Wialon",
        base_url="https://wialon.invalid",
        secret_ref="SYNTHETIC_WIALON_TOKEN",
        webhook_secret_ref="SYNTHETIC_WEBHOOK_KEY",
    )
    db.add_all([customer, contact, integration])
    db.flush()
    unit = Unit(
        tenant_id=tenant.id,
        integration_id=integration.id,
        external_id="synthetic-1",
        name="Synthetic unit",
    )
    db.add(unit)
    db.flush()
    assignment = UnitCustomerAssignment(
        tenant_id=tenant.id,
        unit_id=unit.id,
        customer_id=customer.id,
        valid_from=datetime.now(UTC) - timedelta(hours=1),
        created_by=actor.id,
    )
    db.add_all(
        [
            assignment,
            CustomerContact(
                tenant_id=tenant.id,
                customer_id=customer.id,
                contact_id=contact.id,
                relationship="Synthetic",
            ),
        ]
    )
    db.commit()
    return World(tenant, actor, customer, contact, integration, unit, assignment)


@pytest.fixture
def world(db: Session) -> World:
    return make_world(db)


@pytest.fixture
def bulk_units(db: Session, world: World) -> list[Unit]:
    rows = [
        Unit(
            tenant_id=world.tenant.id,
            integration_id=world.integration.id,
            external_id=f"bulk-{index}",
            name=f"Camion Norte {index}",
        )
        for index in range(3)
    ]
    db.add_all(rows)
    db.commit()
    return rows


@pytest.fixture
def bulk_rule(db: Session, world: World) -> None:
    from lockus.db.models.customers import ConsentRecord
    from lockus.db.models.events import MessageTemplate, NotificationRule, RuleRecipient
    from lockus.db.partitions import ensure_partitions

    ensure_partitions(db)
    template = MessageTemplate(
        tenant_id=world.tenant.id,
        name="Synthetic bulk template",
        meta_template_name="synthetic_bulk",
        category="utility",
        body_preview="{{1}}",
        param_names=["unit"],
    )
    db.add(template)
    db.flush()
    rule = NotificationRule(
        tenant_id=world.tenant.id,
        customer_id=world.customer.id,
        name="Synthetic bulk rule",
        event_type="alarm",
        template_id=template.id,
        param_bindings=["unit.name"],
    )
    db.add(rule)
    db.flush()
    db.add_all(
        [
            RuleRecipient(tenant_id=world.tenant.id, rule_id=rule.id, contact_id=world.contact.id),
            ConsentRecord(
                tenant_id=world.tenant.id,
                contact_id=world.contact.id,
                decision="opt_in",
                source="admin_import",
                occurred_at=datetime.now(UTC) - timedelta(days=1),
            ),
        ]
    )
    db.commit()
