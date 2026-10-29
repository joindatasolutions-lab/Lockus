"""Datos sinteticos para eventos."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.customers import (
    ConsentRecord,
    Contact,
    Customer,
    CustomerContact,
    UnitCustomerAssignment,
)
from lockus.db.models.events import MessageTemplate, NotificationRule, RuleRecipient
from lockus.db.models.wialon import Unit, WialonIntegration
from tests.support.factories import make_tenant


@pytest.fixture
def scenario(clean_db: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("TEST_WIALON_WEBHOOK", "synthetic-secret")
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
        integration = WialonIntegration(
            tenant_id=tenant.id,
            name="Synthetic",
            base_url="https://example.invalid",
            secret_ref="TEST_WIALON_TOKEN",
            webhook_secret_ref="TEST_WIALON_WEBHOOK",
            field_mapping={},
        )
        customer = Customer(tenant_id=tenant.id, name="Synthetic customer")
        contact = Contact(
            tenant_id=tenant.id, full_name="Synthetic contact", phone_e164="+525555555555"
        )
        db.add_all([integration, customer, contact])
        db.flush()
        unit = Unit(
            tenant_id=tenant.id,
            integration_id=integration.id,
            external_id="42",
            name="Synthetic unit",
        )
        template = MessageTemplate(
            tenant_id=tenant.id,
            name="Synthetic template",
            meta_template_name="synthetic",
            category="utility",
            body_preview="{{1}}",
            param_names=["unit"],
        )
        db.add_all([unit, template])
        db.flush()
        rule = NotificationRule(
            tenant_id=tenant.id,
            customer_id=customer.id,
            name="Synthetic rule",
            event_type="alarm",
            template_id=template.id,
            param_bindings=["unit.name"],
        )
        db.add(rule)
        db.flush()
        db.add_all(
            [
                CustomerContact(
                    tenant_id=tenant.id, customer_id=customer.id, contact_id=contact.id
                ),
                UnitCustomerAssignment(
                    tenant_id=tenant.id,
                    unit_id=unit.id,
                    customer_id=customer.id,
                    valid_from=datetime.now(UTC) - timedelta(days=30),
                ),
                RuleRecipient(tenant_id=tenant.id, rule_id=rule.id, contact_id=contact.id),
                ConsentRecord(
                    tenant_id=tenant.id,
                    contact_id=contact.id,
                    decision="opt_in",
                    source="admin_import",
                    occurred_at=datetime.now(UTC) - timedelta(days=1),
                ),
            ]
        )
        db.commit()
        yield db, tenant, integration, unit, customer, contact, rule
