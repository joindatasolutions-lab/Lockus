"""Asignacion masiva HTTP: validacion, SAVEPOINTs, atribucion y reglas existentes."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from lockus.db.models.customers import UnitCustomerAssignment
from lockus.db.models.events import GpsEvent, OutboundMessage
from lockus.rules.engine import evaluate_rules
from tests.clients.conftest import make_world
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_user

pytestmark = pytest.mark.db


async def test_bulk_assigns_all_with_default_time_and_actor(db, client, world, bulk_units):
    await login_as(client, world.actor)
    before = datetime.now(UTC)
    response = await client.post(
        f"/api/v1/customers/{world.customer.id}/unit-assignments",
        headers=csrf_headers(client),
        json={"unit_ids": [str(unit.id) for unit in bulk_units]},
    )
    after = datetime.now(UTC)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["skipped"] == []
    assert {item["unit_id"] for item in result["assigned"]} == {str(unit.id) for unit in bulk_units}
    rows = db.scalars(
        select(UnitCustomerAssignment).where(
            UnitCustomerAssignment.unit_id.in_([unit.id for unit in bulk_units])
        )
    ).all()
    assert len(rows) == len(bulk_units)
    assert {str(row.id) for row in rows} == {item["assignment_id"] for item in result["assigned"]}
    assert all(row.created_by == world.actor.id for row in rows)
    assert all(row.customer_id == world.customer.id for row in rows)
    assert all(before <= row.valid_from <= after and row.valid_to is None for row in rows)
    assert len({row.valid_from for row in rows}) == 1


async def test_bulk_overlap_does_not_rollback_other_units(db, client, world, bulk_units):
    db.add(
        UnitCustomerAssignment(
            tenant_id=world.tenant.id,
            unit_id=bulk_units[1].id,
            customer_id=world.customer.id,
            valid_from=datetime.now(UTC) - timedelta(hours=1),
        )
    )
    db.commit()
    await login_as(client, world.actor)
    response = await client.post(
        f"/api/v1/customers/{world.customer.id}/unit-assignments",
        headers=csrf_headers(client),
        json={"unit_ids": [str(unit.id) for unit in bulk_units]},
    )
    assert response.status_code == 200, response.text
    assert response.json()["skipped"] == [
        {"unit_id": str(bulk_units[1].id), "code": "overlaps_existing_assignment"}
    ]
    assert len(response.json()["assigned"]) == len(bulk_units) - 1
    for unit in bulk_units:
        history = await client.get(f"/api/v1/units/{unit.id}/assignments")
        assert len(history.json()["items"]) == 1
        assert history.json()["items"][0]["customer_name"] == world.customer.name


async def test_bulk_foreign_and_missing_units_have_identical_skip(client, db, world, bulk_units):
    foreign = make_world(db)
    missing = uuid4()
    await login_as(client, world.actor)
    response = await client.post(
        f"/api/v1/customers/{world.customer.id}/unit-assignments",
        headers=csrf_headers(client),
        json={"unit_ids": [str(foreign.unit.id), str(missing), str(bulk_units[0].id)]},
    )
    assert response.status_code == 200
    assert {item["unit_id"] for item in response.json()["skipped"]} == {
        str(foreign.unit.id),
        str(missing),
    }
    assert all(item["code"] == "unit_not_found" for item in response.json()["skipped"])
    assert len(response.json()["assigned"]) == 1
    assert str(foreign.customer.id) not in response.text
    assert str(foreign.tenant.id) not in response.text
    assert str(foreign.assignment.id) not in response.text


@pytest.mark.parametrize("role,expected", [("viewer", 403), ("operator", 200), ("admin", 200)])
async def test_bulk_writer_roles(db, client, world, bulk_units, role, expected):
    await login_as(client, make_user(db, world.tenant, role=role))
    response = await client.post(
        f"/api/v1/customers/{world.customer.id}/unit-assignments",
        headers=csrf_headers(client),
        json={"unit_ids": [str(bulk_units[0].id)]},
    )
    assert response.status_code == expected


async def test_bulk_requires_csrf_and_super_admin_break_glass(db, client, world, bulk_units):
    await login_as(client, world.actor)
    path = f"/api/v1/customers/{world.customer.id}/unit-assignments"
    body = {"unit_ids": [str(bulk_units[0].id)]}
    assert (await client.post(path, json=body)).status_code == 403
    await login_as(client, make_user(db, role="super_admin"))
    headers = {**csrf_headers(client), "X-Tenant-Id": str(world.tenant.id)}
    denied = await client.post(path, headers=headers, json=body)
    assert denied.status_code == 403
    grant = await client.post(
        "/api/v1/break-glass",
        headers=csrf_headers(client),
        json={
            "tenant_id": str(world.tenant.id),
            "reason": "Synthetic bulk emergency",
            "minutes": 5,
        },
    )
    assert grant.status_code == 201
    assigned = await client.post(path, headers=headers, json=body)
    assert assigned.status_code == 200 and len(assigned.json()["assigned"]) == 1


@pytest.mark.parametrize("mode", ["empty", "too_many", "duplicate", "naive", "tenant", "null"])
async def test_bulk_rejects_invalid_payload(client, world, mode):
    await login_as(client, world.actor)
    payload = {"unit_ids": [str(uuid4())]}
    if mode == "empty":
        payload["unit_ids"] = []
    elif mode == "too_many":
        payload["unit_ids"] = [str(uuid4()) for _ in range(501)]
    elif mode == "duplicate":
        payload["unit_ids"] *= 2
    elif mode == "naive":
        payload["valid_from"] = "2026-11-01T12:00:00"
    elif mode == "null":
        payload["valid_from"] = None
    else:
        payload["tenant_id"] = str(world.tenant.id)
    response = await client.post(
        f"/api/v1/customers/{world.customer.id}/unit-assignments",
        headers=csrf_headers(client),
        json=payload,
    )
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "validation_error"


async def test_bulk_foreign_customer_is_404_and_creates_nothing(db, client, world, bulk_units):
    foreign = make_world(db)
    await login_as(client, world.actor)
    response = await client.post(
        f"/api/v1/customers/{foreign.customer.id}/unit-assignments",
        headers=csrf_headers(client),
        json={"unit_ids": [str(unit.id) for unit in bulk_units]},
    )
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert (
        db.scalar(
            select(UnitCustomerAssignment).where(
                UnitCustomerAssignment.unit_id.in_([unit.id for unit in bulk_units])
            )
        )
        is None
    )


async def test_bulk_future_overlap_is_skipped_and_adjacent_start_is_allowed(db, client, world):
    now = datetime.now(UTC)
    world.assignment.valid_from = now + timedelta(hours=1)
    world.assignment.valid_to = now + timedelta(hours=2)
    db.commit()
    await login_as(client, world.actor)
    path = f"/api/v1/customers/{world.customer.id}/unit-assignments"
    conflict = await client.post(
        path,
        headers=csrf_headers(client),
        json={"unit_ids": [str(world.unit.id)], "valid_from": now.isoformat()},
    )
    assert conflict.status_code == 200
    assert conflict.json()["assigned"] == []
    assert conflict.json()["skipped"] == [
        {"unit_id": str(world.unit.id), "code": "overlaps_existing_assignment"}
    ]
    adjacent = await client.post(
        path,
        headers=csrf_headers(client),
        json={
            "unit_ids": [str(world.unit.id)],
            "valid_from": world.assignment.valid_to.isoformat(),
        },
    )
    assert adjacent.status_code == 200
    assert len(adjacent.json()["assigned"]) == 1 and adjacent.json()["skipped"] == []


async def test_bulk_assignment_is_used_by_evaluate_rules(db, client, world, bulk_units, bulk_rule):
    await login_as(client, world.actor)
    now = datetime.now(UTC)
    response = await client.post(
        f"/api/v1/customers/{world.customer.id}/unit-assignments",
        headers=csrf_headers(client),
        json={
            "unit_ids": [str(bulk_units[0].id)],
            "valid_from": (now - timedelta(minutes=1)).isoformat(),
        },
    )
    assert response.status_code == 200
    event = GpsEvent(
        tenant_id=world.tenant.id,
        integration_id=world.integration.id,
        unit_id=bulk_units[0].id,
        event_type="alarm",
        occurred_at=now,
    )
    db.add(event)
    db.flush()
    assert evaluate_rules(db, event, now) == 1
    message = db.scalar(select(OutboundMessage).where(OutboundMessage.gps_event_id == event.id))
    assert message is not None and message.contact_id == world.contact.id
