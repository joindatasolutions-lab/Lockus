"""Busqueda y vigencia del inventario sin consultas por fila."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event

from lockus.db.models.customers import UnitCustomerAssignment
from lockus.domain.clients.units import list_units
from lockus.security.rbac import TenantContext
from tests.clients.conftest import make_world
from tests.support.client import login_as

pytestmark = pytest.mark.db


async def test_inventory_search_unassigned_and_current_customer(db, client, world, bulk_units):
    foreign = make_world(db)
    now = datetime.now(UTC)
    db.add_all(
        [
            UnitCustomerAssignment(
                tenant_id=world.tenant.id,
                unit_id=bulk_units[0].id,
                customer_id=world.customer.id,
                valid_from=now + timedelta(days=1),
            ),
            UnitCustomerAssignment(
                tenant_id=world.tenant.id,
                unit_id=bulk_units[1].id,
                customer_id=world.customer.id,
                valid_from=now - timedelta(days=2),
                valid_to=now - timedelta(days=1),
            ),
        ]
    )
    db.commit()
    await login_as(client, world.actor)
    response = await client.get("/api/v1/units")
    rows = {row["id"]: row for row in response.json()["items"]}
    assert rows[str(world.unit.id)]["current_customer"] == {
        "id": str(world.customer.id),
        "name": world.customer.name,
    }
    assert all(rows[str(unit.id)]["current_customer"] is None for unit in bulk_units)
    assert str(foreign.unit.id) not in rows
    result = await client.get("/api/v1/units?search=cAmIoN%20nOr&unassigned=true")
    assert {row["id"] for row in result.json()["items"]} == {str(unit.id) for unit in bulk_units}
    assert (await client.get("/api/v1/units?search=does-not-exist")).json()["items"] == []
    customers = await client.get("/api/v1/customers?search=THETIC%20cUs")
    assert [row["id"] for row in customers.json()["items"]] == [str(world.customer.id)]


def test_inventory_customer_join_is_one_query(db, world, bulk_units):
    statements = []
    bind = db.get_bind()

    def capture(_conn, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    event.listen(bind, "before_cursor_execute", capture)
    try:
        rows, _ = list_units(db, TenantContext(world.tenant.id), None, 50, None, None)
    finally:
        event.remove(bind, "before_cursor_execute", capture)
    assert len(rows) == len(bulk_units) + 1
    assert len(statements) == 1
    assert next(row for row in rows if row.id == world.unit.id).current_customer.name == (
        world.customer.name
    )
