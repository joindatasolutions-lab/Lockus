"""Admin-only Wialon user associations use the authenticated tenant."""

from lockus.db.models.customers import Customer
from lockus.db.models.wialon_access import WialonUser
from tests.clients.conftest import app, client, db  # noqa: F401
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_tenant, make_user


async def test_admin_associations_are_tenant_scoped(db, client) -> None:  # noqa: F811
    tenant = make_tenant(db)
    other = make_tenant(db)
    admin = make_user(db, tenant, role="admin")
    viewer = make_user(db, tenant, role="viewer")
    customer = Customer(tenant_id=tenant.id, name="Local customer")
    foreign = Customer(tenant_id=other.id, name="Foreign customer")
    pending = WialonUser(
        tenant_id=tenant.id, external_id="20", name="Pending", account_external_id="1"
    )
    hidden = WialonUser(
        tenant_id=other.id, external_id="20", name="Foreign", account_external_id="1"
    )
    db.add_all([customer, foreign, pending, hidden])
    db.commit()

    await login_as(client, viewer)
    assert (await client.get("/api/v1/wialon-users")).status_code == 403
    await login_as(client, admin)
    response = await client.get("/api/v1/wialon-users")
    assert [row["name"] for row in response.json()["items"]] == ["Pending"]
    for target, chosen in ((pending, foreign), (hidden, customer)):
        response = await client.patch(
            f"/api/v1/wialon-users/{target.id}",
            headers=csrf_headers(client),
            json={"customer_id": str(chosen.id)},
        )
        assert response.status_code == 404
        assert response.headers["content-type"] == "application/problem+json"
    for customer_id in (str(customer.id), None):
        response = await client.patch(
            f"/api/v1/wialon-users/{pending.id}",
            headers=csrf_headers(client),
            json={"customer_id": customer_id},
        )
        assert response.status_code == 200
        assert response.json()["customer_id"] == customer_id
