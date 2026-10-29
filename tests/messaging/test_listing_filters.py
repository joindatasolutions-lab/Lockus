from datetime import UTC, datetime, timedelta
from uuid import uuid7

import pytest

from lockus.db.models.capture import TestNumber as AllowedNumber
from lockus.db.models.customers import Contact, Customer
from lockus.db.models.events import MessageTemplate, NotificationRule, OutboundMessage
from lockus.db.models.messaging import Conversation, InboundMessage
from tests.clients.conftest import make_world
from tests.support.client import login_as

pytest_plugins = ("tests.clients.conftest",)
pytestmark = pytest.mark.db


async def test_pages_and_tenant_isolation(db, client, world):
    world.actor.can_use_test_mode = True
    other = make_world(db)
    stamp = datetime.now(UTC)
    expected = {
        key: set() for key in ("templates", "rules", "test-numbers", "conversations", "messages")
    }
    conversation = None
    for i in range(3):
        contact = Contact(
            tenant_id=world.tenant.id, full_name="Synthetic", phone_e164=f"+52555555555{i}"
        )
        template = MessageTemplate(
            tenant_id=world.tenant.id,
            name=f"T{i}",
            meta_template_name=f"t{i}",
            category="utility",
            body_preview="Synthetic",
            created_at=stamp,
        )
        db.add_all([contact, template])
        db.flush()
        conversation = Conversation(
            tenant_id=world.tenant.id, contact_id=contact.id, created_at=stamp
        )
        rule = NotificationRule(
            tenant_id=world.tenant.id,
            customer_id=world.customer.id,
            name=f"R{i}",
            event_type="alarm",
            template_id=template.id,
            created_at=stamp,
        )
        number = AllowedNumber(
            tenant_id=world.tenant.id, phone_e164=contact.phone_e164, created_at=stamp
        )
        db.add_all([conversation, rule, number])
        db.flush()
        message = OutboundMessage(
            tenant_id=world.tenant.id,
            customer_id=world.customer.id,
            contact_id=contact.id,
            conversation_id=conversation.id,
            kind="text",
            category="service",
            body_rendered="Synthetic",
            status="sent",
            created_at=stamp,
        )
        db.add(message)
        db.flush()
        for key, item in (
            ("templates", template),
            ("rules", rule),
            ("test-numbers", number),
            ("conversations", conversation),
            ("messages", message),
        ):
            expected[key].add(str(item.id))
    foreign = Conversation(tenant_id=other.tenant.id, contact_id=other.contact.id, created_at=stamp)
    foreign_template = MessageTemplate(
        tenant_id=other.tenant.id,
        name="Foreign",
        meta_template_name="foreign",
        category="utility",
        body_preview="Synthetic",
        created_at=stamp,
    )
    db.add_all([foreign, foreign_template])
    db.flush()
    db.add_all(
        [
            NotificationRule(
                tenant_id=other.tenant.id,
                customer_id=other.customer.id,
                name="Foreign",
                event_type="alarm",
                template_id=foreign_template.id,
                created_at=stamp,
            ),
            AllowedNumber(
                tenant_id=other.tenant.id, phone_e164=other.contact.phone_e164, created_at=stamp
            ),
            OutboundMessage(
                tenant_id=other.tenant.id,
                customer_id=other.customer.id,
                contact_id=other.contact.id,
                conversation_id=foreign.id,
                kind="text",
                category="service",
                body_rendered="Synthetic",
                status="sent",
                created_at=stamp,
            ),
        ]
    )
    db.commit()
    await login_as(client, world.actor)
    for resource, ids in expected.items():
        got = []
        cursor = None
        while True:
            params = {"limit": 1}
            if cursor is not None:
                params["cursor"] = cursor
            response = await client.get(f"/api/v1/{resource}", params=params)
            assert response.status_code == 200, response.text
            page = response.json()
            got.extend(item["id"] for item in page["items"])
            cursor = page["next_cursor"]
            if cursor is None:
                break
        assert len(got) == len(ids) and set(got) == ids
        invalid = await client.get(f"/api/v1/{resource}", params={"cursor": "bad"})
        assert invalid.status_code == 422 and invalid.json()["code"] == "validation_error"
    assert (await client.get(f"/api/v1/conversations/{foreign.id}/messages")).status_code == 404
    assert conversation is not None
    db.add_all(
        [
            InboundMessage(
                tenant_id=world.tenant.id,
                contact_id=conversation.contact_id,
                conversation_id=conversation.id,
                wamid=f"synthetic-{i}",
                msg_type="text",
                received_at=stamp,
                created_at=stamp,
                id=uuid7(),
            )
            for i in range(3)
        ]
    )
    db.commit()
    got = []
    cursor = None
    while True:
        params = {"limit": 1}
        if cursor is not None:
            params["cursor"] = cursor
        response = await client.get(
            f"/api/v1/conversations/{conversation.id}/messages", params=params
        )
        assert response.status_code == 200
        page = response.json()
        got.extend(item["id"] for item in page["items"])
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(got) == 4 and len(set(got)) == 4
    invalid = await client.get(
        f"/api/v1/conversations/{conversation.id}/messages", params={"cursor": "bad"}
    )
    assert invalid.status_code == 422


async def test_combined_message_filters(db, client, world):
    now = datetime.now(UTC)
    other = make_world(db)
    customer = Customer(tenant_id=world.tenant.id, name="Other customer")
    db.add(customer)
    db.flush()
    rows = [
        OutboundMessage(
            tenant_id=world.tenant.id,
            customer_id=world.customer.id,
            contact_id=world.contact.id,
            kind="text",
            category="service",
            body_rendered="Synthetic",
            status="sent",
            created_at=now,
        ),
        OutboundMessage(
            tenant_id=world.tenant.id,
            customer_id=customer.id,
            contact_id=world.contact.id,
            kind="text",
            category="service",
            body_rendered="Synthetic",
            status="sent",
            created_at=now,
        ),
        OutboundMessage(
            tenant_id=world.tenant.id,
            customer_id=world.customer.id,
            contact_id=world.contact.id,
            kind="text",
            category="service",
            body_rendered="Synthetic",
            status="failed",
            created_at=now,
        ),
        OutboundMessage(
            tenant_id=other.tenant.id,
            customer_id=other.customer.id,
            contact_id=other.contact.id,
            kind="text",
            category="service",
            body_rendered="Synthetic",
            status="sent",
            created_at=now,
        ),
    ]
    db.add_all(rows)
    db.commit()
    await login_as(client, world.actor)
    params = {
        "status": "sent",
        "customer_id": str(world.customer.id),
        "contact_id": str(world.contact.id),
        "from": (now - timedelta(seconds=1)).isoformat(),
        "to": (now + timedelta(seconds=1)).isoformat(),
    }
    response = await client.get("/api/v1/messages", params=params)
    assert response.status_code == 200 and [x["id"] for x in response.json()["items"]] == [
        str(rows[0].id)
    ]
    params["customer_id"] = str(other.customer.id)
    assert (await client.get("/api/v1/messages", params=params)).json()["items"] == []
    params["from"], params["to"] = params["to"], params["from"]
    response = await client.get("/api/v1/messages", params=params)
    assert response.status_code == 422 and response.json()["code"] == "validation_error"
