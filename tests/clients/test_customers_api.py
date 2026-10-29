"""CRUD de clientes, vinculos, cursores y autorizacion de roles."""

import pytest

from tests.clients.conftest import make_world
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_user

pytestmark = pytest.mark.db


async def test_customer_crud_conflicts_filters_and_links(db, client, world):
    await login_as(client, world.actor)
    created = await client.post(
        "/api/v1/customers",
        headers=csrf_headers(client),
        json={"name": "Second", "legal_name": "Synthetic SA"},
    )
    assert created.status_code == 201, created.text
    customer = created.json()
    assert customer["name"] == "Second" and "tenant_id" not in customer
    duplicate = await client.post(
        "/api/v1/customers", headers=csrf_headers(client), json={"name": "SECOND"}
    )
    assert duplicate.status_code == 409 and duplicate.json()["code"] == "conflict"
    assert duplicate.headers["content-type"] == "application/problem+json"
    path = f"/api/v1/customers/{customer['id']}"
    assert (await client.get(path)).json() == customer
    updated = await client.patch(
        path, headers=csrf_headers(client), json={"status": "inactive", "notes": "Synthetic note"}
    )
    assert updated.status_code == 200 and updated.json()["status"] == "inactive"
    assert updated.json()["updated_at"] >= customer["updated_at"]
    filtered = (await client.get("/api/v1/customers?q=second&status=inactive")).json()
    assert [row["id"] for row in filtered["items"]] == [customer["id"]]
    linked = await client.post(
        path + "/contacts",
        headers=csrf_headers(client),
        json={"contact_id": str(world.contact.id), "relationship": "driver"},
    )
    assert linked.status_code == 201 and linked.json()["relationship"] == "driver"
    assert (
        await client.delete(path + f"/contacts/{world.contact.id}", headers=csrf_headers(client))
    ).status_code == 204
    assert (
        await client.delete(path + f"/contacts/{world.contact.id}", headers=csrf_headers(client))
    ).status_code == 404


async def test_descending_cursor_contract_and_tenant_scope(db, client, world):
    foreign = make_world(db)
    await login_as(client, world.actor)
    new = await client.post(
        "/api/v1/customers", headers=csrf_headers(client), json={"name": "Newest"}
    )
    first = (await client.get("/api/v1/customers?limit=1")).json()
    assert first["items"][0]["id"] == new.json()["id"]
    assert first["next_cursor"]
    second = (
        await client.get("/api/v1/customers", params={"limit": 1, "cursor": first["next_cursor"]})
    ).json()
    assert second["items"][0]["id"] == str(world.customer.id)
    assert second["next_cursor"] is None
    assert str(foreign.customer.id) not in str(first) + str(second)
    for params in ({"cursor": "bad"}, {"limit": 0}, {"limit": 201}, {"status": "unknown"}):
        response = await client.get("/api/v1/customers", params=params)
        assert response.status_code == 422 and response.json()["code"] == "validation_error"


@pytest.mark.parametrize("role,status", [("admin", 201), ("operator", 201), ("viewer", 403)])
async def test_customer_write_roles_and_csrf(db, client, world, role, status):
    actor = make_user(db, world.tenant, role=role)
    await login_as(client, actor)
    assert (await client.get("/api/v1/customers")).status_code == 200
    missing = await client.post("/api/v1/customers", json={"name": "No CSRF"})
    assert missing.status_code == 403 and missing.json()["code"] == "csrf_failed"
    response = await client.post(
        "/api/v1/customers", headers=csrf_headers(client), json={"name": "Allowed"}
    )
    assert response.status_code == status


async def test_tenant_cannot_be_supplied_and_required_fields_cannot_be_cleared(client, world):
    await login_as(client, world.actor)
    for payload in ({"name": "Injected", "tenant_id": str(world.tenant.id)}, {"name": ""}):
        assert (
            await client.post("/api/v1/customers", headers=csrf_headers(client), json=payload)
        ).status_code == 422
    response = await client.patch(
        f"/api/v1/customers/{world.customer.id}", headers=csrf_headers(client), json={"name": None}
    )
    assert response.status_code == 422 and response.json()["code"] == "validation_error"


async def test_clients_require_session_and_super_admin_break_glass(db, client, world):
    assert (await client.get("/api/v1/customers")).status_code == 401
    actor = make_user(db, role="super_admin")
    await login_as(client, actor)
    headers = {"X-Tenant-Id": str(world.tenant.id)}
    denied = await client.get("/api/v1/contacts", headers=headers)
    assert denied.status_code == 403 and denied.json()["code"] == "break_glass_required"
    granted = await client.post(
        "/api/v1/break-glass",
        headers=csrf_headers(client),
        json={"tenant_id": str(world.tenant.id), "reason": "Synthetic emergency", "minutes": 5},
    )
    assert granted.status_code == 201
    visible = await client.get(f"/api/v1/contacts/{world.contact.id}", headers=headers)
    assert visible.status_code == 200 and visible.json()["phone_e164"] == world.contact.phone_e164
