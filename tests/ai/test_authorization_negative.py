import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from lockus.ai.client import AIResponse, FakeAIClient, ToolCall
from lockus.ai.gateway import answer_inbound
from lockus.db.models.ai import AIToolExecution
from lockus.db.models.customers import Contact, Customer, UnitAccessGrant, UnitCustomerAssignment
from lockus.db.models.wialon import Unit, WialonIntegration
from tests.support.factories import make_tenant


@pytest.mark.parametrize(
    "case", ["missing", "revoked", "expired", "other_contact", "other_customer", "other_tenant"]
)
def test_unauthorized_unit_is_never_disclosed(world, case):
    db, tenant, customer, contact, unit, conversation, inbound = world
    now = datetime.now(UTC)
    grant = db.scalar(select(UnitAccessGrant))
    if case == "missing":
        db.delete(grant)
    elif case == "revoked":
        grant.revoked_at = now
    elif case == "expired":
        grant.valid_until = now - timedelta(hours=1)
    elif case == "other_contact":
        other = Contact(tenant_id=tenant.id, full_name="Other", phone_e164="+525555555556")
        db.add(other)
        db.flush()
        grant.contact_id = other.id
    elif case == "other_customer":
        other_customer = Customer(tenant_id=tenant.id, name="Other customer")
        db.add(other_customer)
        db.flush()
        db.scalar(select(UnitCustomerAssignment)).customer_id = other_customer.id
    else:
        db.delete(grant)
        db.flush()
        other_tenant = make_tenant(db)
        other_contact = Contact(
            tenant_id=other_tenant.id, full_name="Other", phone_e164="+525555555556"
        )
        integration = WialonIntegration(
            tenant_id=other_tenant.id,
            name="Other",
            base_url="https://example.invalid",
            secret_ref="TEST_TOKEN",
            webhook_secret_ref="TEST_WEBHOOK",
        )
        db.add_all([other_contact, integration])
        db.flush()
        other_unit = Unit(
            tenant_id=other_tenant.id,
            integration_id=integration.id,
            external_id="other",
            name="Other",
        )
        db.add(other_unit)
        db.flush()
        db.add(
            UnitAccessGrant(
                tenant_id=other_tenant.id,
                unit_id=other_unit.id,
                contact_id=other_contact.id,
                valid_from=now - timedelta(hours=1),
            )
        )
    db.commit()
    fake = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("c", "get_last_position", {"unit_ref": "U1"})]),
            AIResponse(text="No autorizado"),
        ]
    )
    reply = answer_inbound(db, inbound, client=fake)
    assert json.loads(fake.inputs[1][-1]["output"]) == {"error": "not_authorized"}
    assert "Secret truck" not in reply and "Secret location" not in reply
    db.expire_all()
    assert db.scalar(select(AIToolExecution)).authorized is False
