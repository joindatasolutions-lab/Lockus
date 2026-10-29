"""Tenant-scoped linked contacts and rule recipients."""

import pytest

from tests.clients.conftest import make_world
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_user

pytestmark = pytest.mark.db


async def test_contact_and_recipient_readers_pagination_and_isolation(db, client, world):
    foreign = make_world(db)
    await login_as(client, world.actor)
    customer_path = f"/api/v1/customers/{world.customer.id}/contacts"
    second = await client.post(
        "/api/v1/contacts",
        headers=csrf_headers(client),
        json={"full_name": "Other synthetic", "phone_e164": "+5215512341111"},
    )
    assert second.status_code == 201
    second_id = second.json()["id"]
    assert (
        await client.post(
            customer_path, headers=csrf_headers(client), json={"contact_id": second_id}
        )
    ).status_code == 201
    template = await client.post(
        "/api/v1/templates",
        headers=csrf_headers(client),
        json={
            "name": "Aviso",
            "meta_template_name": "aviso",
            "category": "utility",
            "body_preview": "Test",
        },
    )
    assert template.status_code == 201
    template_id = template.json()["id"]
    assert (
        await client.post(
            f"/api/v1/templates/{template_id}/status",
            headers=csrf_headers(client),
            json={"status": "approved"},
        )
    ).status_code == 200
    rule = await client.post(
        "/api/v1/rules",
        headers=csrf_headers(client),
        json={
            "name": "Rule",
            "event_type": "alarm",
            "customer_id": str(world.customer.id),
            "template_id": template_id,
            "recipient_contact_ids": [str(world.contact.id), second_id],
        },
    )
    assert rule.status_code == 201, rule.text
    recipients_path = f"/api/v1/rules/{rule.json()['id']}/recipients"
    for path in (customer_path, recipients_path):
        first = await client.get(path, params={"limit": 1})
        assert first.status_code == 200
        assert len(first.json()["items"]) == 1 and first.json()["next_cursor"]
        second_page = await client.get(
            path, params={"limit": 1, "cursor": first.json()["next_cursor"]}
        )
        assert second_page.status_code == 200 and second_page.json()["next_cursor"] is None
        assert {first.json()["items"][0]["id"], second_page.json()["items"][0]["id"]} == {
            str(world.contact.id),
            second_id,
        }
        assert (await client.get(path, params={"cursor": "invalid"})).status_code == 422
    assert (
        await client.get(f"/api/v1/customers/{foreign.customer.id}/contacts")
    ).status_code == 404
    foreign_actor = foreign.actor
    await login_as(client, foreign_actor)
    assert (await client.get(recipients_path)).status_code == 404
    for role in ("viewer", "operator", "admin"):
        actor = make_user(db, world.tenant, role=role)
        await login_as(client, actor)
        for path in (customer_path, recipients_path):
            response = await client.get(path)
            assert response.status_code == 200
            phones = {item["phone_e164"] for item in response.json()["items"]}
            assert ("+52xxxxxxx5678" if role == "viewer" else "+5215512345678") in phones


async def test_new_readers_require_break_glass(db, client, world):
    await login_as(client, world.actor)
    template = await client.post(
        "/api/v1/templates",
        headers=csrf_headers(client),
        json={"name": "T", "meta_template_name": "t", "category": "utility", "body_preview": "T"},
    )
    template_id = template.json()["id"]
    await client.post(
        f"/api/v1/templates/{template_id}/status",
        headers=csrf_headers(client),
        json={"status": "approved"},
    )
    rule = await client.post(
        "/api/v1/rules",
        headers=csrf_headers(client),
        json={
            "name": "R",
            "event_type": "alarm",
            "customer_id": str(world.customer.id),
            "template_id": template_id,
        },
    )
    paths = [
        f"/api/v1/customers/{world.customer.id}/contacts",
        f"/api/v1/rules/{rule.json()['id']}/recipients",
    ]
    await login_as(client, make_user(db, role="super_admin"))
    headers = {"X-Tenant-Id": str(world.tenant.id)}
    for path in paths:
        assert (await client.get(path, headers=headers)).status_code == 403
    grant = await client.post(
        "/api/v1/break-glass",
        headers=csrf_headers(client),
        json={"tenant_id": str(world.tenant.id), "reason": "Synthetic emergency", "minutes": 5},
    )
    assert grant.status_code == 201
    for path in paths:
        assert (await client.get(path, headers=headers)).status_code == 200
