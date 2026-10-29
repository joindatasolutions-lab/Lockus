"""Solapes, limites [), grants validos y errores de pertenencia."""

from datetime import UTC, datetime, timedelta

import psycopg
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.models.customers import (
    Customer,
    CustomerContact,
    UnitAccessGrant,
    UnitCustomerAssignment,
)
from lockus.db.models.wialon import Unit
from lockus.domain.clients.common import find
from lockus.security.rbac import TenantContext
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_user

pytestmark = pytest.mark.db


def test_locked_lookup_refreshes_a_previously_loaded_assignment(db, world):
    context = TenantContext(world.tenant.id)
    with Session(db.get_bind(), expire_on_commit=False) as first:
        initial = find(first, context, UnitCustomerAssignment, world.assignment.id)
        assert initial.valid_to is None
        with Session(db.get_bind()) as second:
            assignment = find(second, context, UnitCustomerAssignment, world.assignment.id)
            valid_to = datetime.now(UTC)
            assignment.valid_to = valid_to
            second.commit()
        locked = find(first, context, UnitCustomerAssignment, world.assignment.id, for_update=True)
        assert locked is initial and locked.valid_to == valid_to


async def test_unit_inventory_patch_filter_and_cursor(db, client, world):
    second = Unit(
        tenant_id=world.tenant.id,
        integration_id=world.integration.id,
        external_id="synthetic-2",
        name="Other unit",
    )
    db.add(second)
    db.commit()
    await login_as(client, world.actor)
    path = f"/api/v1/units/{world.unit.id}"
    assert (await client.get(path)).json()["external_id"] == world.unit.external_id
    patched = await client.patch(
        path, headers=csrf_headers(client), json={"alias": "Truck", "plate": "SYNTH"}
    )
    assert patched.status_code == 200 and patched.json()["alias"] == "Truck"
    assert "raw" not in patched.json()
    listed = (
        await client.get(
            "/api/v1/units", params={"customer_id": str(world.customer.id), "q": "Truck"}
        )
    ).json()
    assert [r["id"] for r in listed["items"]] == [str(world.unit.id)]
    first = (await client.get("/api/v1/units?limit=1")).json()
    assert first["items"][0]["id"] == str(second.id) and first["next_cursor"]
    last = (
        await client.get("/api/v1/units", params={"limit": 1, "cursor": first["next_cursor"]})
    ).json()
    assert last["items"][0]["id"] == str(world.unit.id) and last["next_cursor"] is None
    assert (
        await client.patch(path, headers=csrf_headers(client), json={"external_id": "overwrite"})
    ).status_code == 422


async def test_overlap_conflict_close_and_adjacent_reassignment(db, client, world):
    await login_as(client, world.actor)
    path = f"/api/v1/units/{world.unit.id}/assignments"
    now = datetime.now(UTC)
    payload = {"customer_id": str(world.customer.id), "valid_from": now.isoformat()}
    response = await client.post(path, headers=csrf_headers(client), json=payload)
    assert response.status_code == 409 and response.json()["code"] == "conflict"
    assert response.headers["content-type"] == "application/problem+json"
    assert (
        len(
            db.scalars(
                select(UnitCustomerAssignment).where(UnitCustomerAssignment.valid_to.is_(None))
            ).all()
        )
        == 1
    )
    close_path = f"/api/v1/assignments/{world.assignment.id}/close"
    closed = await client.post(
        close_path, headers=csrf_headers(client), json={"valid_to": now.isoformat()}
    )
    assert closed.status_code == 200 and datetime.fromisoformat(closed.json()["valid_to"]) == now
    assert (await client.post(close_path, headers=csrf_headers(client))).status_code == 409
    adjacent = await client.post(path, headers=csrf_headers(client), json=payload)
    assert adjacent.status_code == 201, adjacent.text
    assert adjacent.json()["created_by"] == str(world.actor.id)
    history = (await client.get(path + "?limit=1")).json()
    assert history["next_cursor"] and history["items"][0]["id"] == adjacent.json()["id"]
    last = (await client.get(path, params={"cursor": history["next_cursor"], "limit": 1})).json()
    assert last["next_cursor"] is None and last["items"][0]["id"] == str(world.assignment.id)


def test_exclusion_reports_23p01_at_database(db, world, clean_db):
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        with pytest.raises(psycopg.errors.ExclusionViolation) as error, conn.transaction():
            conn.execute(
                "INSERT INTO asignaciones_unidades "
                "(id_organizacion, id_unidad, id_cliente, valido_desde) VALUES (%s,%s,%s,now())",
                (world.tenant.id, world.unit.id, world.customer.id),
            )
        assert error.value.sqlstate == "23P01"
        assert error.value.diag.constraint_name == "com_asignaciones_unidades_sin_solapes"


@pytest.mark.parametrize("mode", ["unlinked", "wrong_customer", "ended", "future"])
async def test_grant_rejects_contact_without_current_ownership(db, client, world, mode):
    if mode == "unlinked":
        db.delete(db.get(CustomerContact, (world.tenant.id, world.customer.id, world.contact.id)))
    elif mode == "wrong_customer":
        customer = Customer(tenant_id=world.tenant.id, name="Other")
        db.add(customer)
        db.flush()
        world.assignment.customer_id = customer.id
    elif mode == "ended":
        world.assignment.valid_to = datetime.now(UTC) - timedelta(minutes=1)
    else:
        world.assignment.valid_from = datetime.now(UTC) + timedelta(hours=1)
    db.commit()
    await login_as(client, world.actor)
    response = await client.post(
        "/api/v1/access-grants",
        headers=csrf_headers(client),
        json={"contact_id": str(world.contact.id), "unit_id": str(world.unit.id)},
    )
    assert response.status_code == 422 and response.json()["code"] == "unit_not_owned_by_customer"
    assert db.scalars(select(UnitAccessGrant)).all() == []


async def test_grants_validity_unique_revoke_filters_and_pagination(db, client, world):
    await login_as(client, world.actor)
    payload = {"contact_id": str(world.contact.id), "unit_id": str(world.unit.id)}
    expired = await client.post(
        "/api/v1/access-grants",
        headers=csrf_headers(client),
        json={**payload, "valid_until": (datetime.now(UTC) - timedelta(seconds=1)).isoformat()},
    )
    assert expired.status_code == 422 and expired.json()["code"] == "validation_error"
    until = datetime.now(UTC) + timedelta(days=1)
    created = await client.post(
        "/api/v1/access-grants",
        headers=csrf_headers(client),
        json={**payload, "valid_until": until.isoformat()},
    )
    assert created.status_code == 201 and created.json()["revoked_at"] is None
    assert created.json()["granted_by"] == str(world.actor.id)
    duplicate = await client.post(
        "/api/v1/access-grants", headers=csrf_headers(client), json=payload
    )
    assert duplicate.status_code == 409 and duplicate.json()["code"] == "conflict"
    path = f"/api/v1/access-grants/{created.json()['id']}/revoke"
    revoked = await client.post(path, headers=csrf_headers(client))
    assert revoked.status_code == 200 and revoked.json()["revoked_at"]
    assert (await client.post(path, headers=csrf_headers(client))).json()[
        "revoked_at"
    ] == revoked.json()["revoked_at"]
    again = await client.post("/api/v1/access-grants", headers=csrf_headers(client), json=payload)
    assert again.status_code == 201 and again.json()["valid_until"] is None
    first = (await client.get("/api/v1/access-grants", params={**payload, "limit": 1})).json()
    assert first["items"][0]["id"] == again.json()["id"]
    last = (
        await client.get(
            "/api/v1/access-grants", params={**payload, "limit": 1, "cursor": first["next_cursor"]}
        )
    ).json()
    assert last["items"][0]["id"] == created.json()["id"] and last["next_cursor"] is None


@pytest.mark.parametrize("role", ["operator", "viewer"])
async def test_grant_management_is_admin_only(db, client, world, role):
    await login_as(client, make_user(db, world.tenant, role=role))
    assert (await client.get("/api/v1/access-grants")).status_code == 403
    response = await client.post(
        "/api/v1/access-grants",
        headers=csrf_headers(client),
        json={"contact_id": str(world.contact.id), "unit_id": str(world.unit.id)},
    )
    assert response.status_code == 403


async def test_assignment_window_and_default_close(client, world):
    await login_as(client, world.actor)
    now = datetime.now(UTC).isoformat()
    invalid = await client.post(
        f"/api/v1/units/{world.unit.id}/assignments",
        headers=csrf_headers(client),
        json={"customer_id": str(world.customer.id), "valid_from": now, "valid_to": now},
    )
    assert invalid.status_code == 422 and invalid.json()["code"] == "validation_error"
    path = f"/api/v1/assignments/{world.assignment.id}/close"
    invalid = await client.post(
        path,
        headers=csrf_headers(client),
        json={"valid_to": world.assignment.valid_from.isoformat()},
    )
    assert invalid.status_code == 422
    closed = await client.post(path, headers=csrf_headers(client))
    assert closed.status_code == 200 and closed.json()["valid_to"]
