import pytest

from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_user

pytest_plugins = ("tests.clients.conftest",)
pytestmark = pytest.mark.db


async def test_rules_require_approved_template_and_writer(db, client, world):
    await login_as(client, world.actor)
    created = await client.post(
        "/api/v1/templates",
        headers=csrf_headers(client),
        json={
            "name": "Synthetic",
            "meta_template_name": "synthetic",
            "category": "utility",
            "body_preview": "Synthetic",
        },
    )
    assert created.status_code == 201, created.text
    identifier = created.json()["id"]
    payload = {
        "name": "Synthetic",
        "event_type": "alarm",
        "customer_id": str(world.customer.id),
        "template_id": identifier,
    }
    denied = await client.post("/api/v1/rules", headers=csrf_headers(client), json=payload)
    assert denied.status_code == 422 and denied.json()["code"] == "template_not_approved"
    approved = await client.post(
        f"/api/v1/templates/{identifier}/status",
        headers=csrf_headers(client),
        json={"status": "approved"},
    )
    assert approved.status_code == 200
    rule = await client.post("/api/v1/rules", headers=csrf_headers(client), json=payload)
    assert rule.status_code == 201, rule.text
    linked = await client.put(
        f"/api/v1/rules/{rule.json()['id']}/recipients",
        headers=csrf_headers(client),
        json={"contact_ids": [str(world.contact.id)]},
    )
    assert linked.status_code == 204
    viewer = make_user(db, world.tenant, role="viewer")
    await login_as(client, viewer)
    denied = await client.post("/api/v1/rules", headers=csrf_headers(client), json=payload)
    assert denied.status_code == 403 and denied.json()["code"] == "forbidden"
