"""Cada ruta con referencias ajenas devuelve 404, incluso en filtros y cuerpos."""

from datetime import UTC, datetime

import psycopg
import pytest

from lockus.db.models.customers import UnitAccessGrant
from tests.clients.conftest import make_world
from tests.support.client import csrf_headers, login_as

pytestmark = pytest.mark.db

CASES = [
    ("GET", "/customers/{customer}", None),
    ("PATCH", "/customers/{customer}", {"name": "Changed"}),
    ("GET", "/customers/{customer}/contacts", None),
    ("POST", "/customers/{customer}/contacts", {"contact_id": "{local_contact}"}),
    ("POST", "/customers/{local_customer}/contacts", {"contact_id": "{contact}"}),
    ("DELETE", "/customers/{customer}/contacts/{local_contact}", None),
    ("DELETE", "/customers/{local_customer}/contacts/{contact}", None),
    ("GET", "/contacts/{contact}", None),
    ("PATCH", "/contacts/{contact}", {"full_name": "Changed"}),
    ("GET", "/contacts/{contact}/consents", None),
    (
        "POST",
        "/contacts/{contact}/consents",
        {"decision": "opt_in", "source": "web_form", "occurred_at": "{now}"},
    ),
    ("GET", "/units?customer_id={customer}", None),
    ("GET", "/units/{unit}", None),
    ("PATCH", "/units/{unit}", {"alias": "Changed"}),
    ("GET", "/units/{unit}/assignments", None),
    (
        "POST",
        "/units/{unit}/assignments",
        {"customer_id": "{local_customer}", "valid_from": "{now}"},
    ),
    (
        "POST",
        "/units/{local_unit}/assignments",
        {"customer_id": "{customer}", "valid_from": "{now}"},
    ),
    ("POST", "/customers/{customer}/unit-assignments", {"unit_ids": ["{local_unit}"]}),
    ("POST", "/assignments/{assignment}/close", {}),
    ("GET", "/access-grants?contact_id={contact}", None),
    ("GET", "/access-grants?unit_id={unit}", None),
    ("POST", "/access-grants", {"contact_id": "{contact}", "unit_id": "{local_unit}"}),
    ("POST", "/access-grants", {"contact_id": "{local_contact}", "unit_id": "{unit}"}),
    ("POST", "/access-grants/{grant}/revoke", None),
]


def _fill(value, values):
    if isinstance(value, str):
        return value.format(**values)
    if isinstance(value, list):
        return [_fill(item, values) for item in value]
    return value


@pytest.mark.parametrize("method,path,body", CASES)
async def test_every_reference_route_hides_other_tenant(db, client, world, method, path, body):
    foreign = make_world(db)
    grant = UnitAccessGrant(
        tenant_id=foreign.tenant.id, contact_id=foreign.contact.id, unit_id=foreign.unit.id
    )
    db.add(grant)
    db.commit()
    values = {
        "customer": str(foreign.customer.id),
        "contact": str(foreign.contact.id),
        "unit": str(foreign.unit.id),
        "assignment": str(foreign.assignment.id),
        "grant": str(grant.id),
        "local_customer": str(world.customer.id),
        "local_contact": str(world.contact.id),
        "local_unit": str(world.unit.id),
        "now": datetime.now(UTC).isoformat(),
    }
    await login_as(client, world.actor)
    response = await client.request(
        method,
        "/api/v1" + path.format(**values),
        headers={**csrf_headers(client), "X-Tenant-Id": str(foreign.tenant.id)},
        json={key: _fill(value, values) for key, value in body.items()} if body else body,
    )
    assert response.status_code == 404, response.text
    assert response.json()["code"] == "not_found"
    assert response.headers["content-type"] == "application/problem+json"
    db.expire_all()
    assert foreign.customer.name == "Synthetic customer"
    assert foreign.contact.full_name == "Synthetic contact"
    assert foreign.unit.alias is None and foreign.assignment.valid_to is None
    assert grant.revoked_at is None


def test_isolation_cases_cover_every_route_with_a_reference(app):
    tags = {"customers", "contacts", "consents", "units", "access-grants"}
    collection_only = {
        ("GET", "/customers"),
        ("POST", "/customers"),
        ("GET", "/contacts"),
        ("POST", "/contacts"),
    }
    covered = set()
    for method, path, _ in CASES:
        # Normalizar los nombres de parametros a los que usa OpenAPI.
        for source, target in (
            ("local_customer", "customer_id"),
            ("customer", "customer_id"),
            ("local_contact", "contact_id"),
            ("contact", "contact_id"),
            ("local_unit", "unit_id"),
            ("unit", "unit_id"),
            ("assignment", "assignment_id"),
            ("grant", "grant_id"),
        ):
            path = path.replace("{" + source + "}", "{" + target + "}")
        covered.add((method, path.split("?")[0]))
    actual = {
        (method.upper(), path.removeprefix("/api/v1"))
        for path, operations in app.openapi()["paths"].items()
        for method, operation in operations.items()
        if tags.intersection(operation.get("tags", []))
    }
    assert actual == covered | collection_only


async def test_collection_routes_scope_and_create_in_session_tenant(db, client, world):
    foreign = make_world(db)
    await login_as(client, world.actor)
    for resource, local, other, payload in (
        ("customers", world.customer, foreign.customer, {"name": "Created in session tenant"}),
        (
            "contacts",
            world.contact,
            foreign.contact,
            {"full_name": "Created in session tenant", "phone_e164": "+12345678"},
        ),
    ):
        rows = (
            await client.get(f"/api/v1/{resource}", headers={"X-Tenant-Id": str(foreign.tenant.id)})
        ).json()["items"]
        assert [row["id"] for row in rows] == [str(local.id)]
        assert str(other.id) not in str(rows)
        created = await client.post(
            f"/api/v1/{resource}",
            headers={**csrf_headers(client), "X-Tenant-Id": str(foreign.tenant.id)},
            json=payload,
        )
        assert created.status_code == 201
        await login_as(client, foreign.actor)
        assert (await client.get(f"/api/v1/{resource}/{created.json()['id']}")).status_code == 404
        await login_as(client, world.actor)


@pytest.mark.parametrize("foreign_side", ["contact", "customer"])
def test_composite_customer_contact_fk_rejects_cross_tenant_23503(
    db, world, clean_db, foreign_side
):
    foreign = make_world(db)
    customer = foreign.customer if foreign_side == "customer" else world.customer
    contact = foreign.contact if foreign_side == "contact" else world.contact
    with psycopg.connect(clean_db.replace("postgresql+psycopg://", "postgresql://")) as conn:
        with pytest.raises(psycopg.errors.ForeignKeyViolation) as error, conn.transaction():
            conn.execute(
                "INSERT INTO clientes_contactos (id_organizacion,id_cliente,id_contacto) "
                "VALUES (%s,%s,%s)",
                (world.tenant.id, customer.id, contact.id),
            )
        assert error.value.sqlstate == "23503"
