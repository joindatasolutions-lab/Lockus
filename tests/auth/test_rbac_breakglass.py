"""Aislamiento, denegaciones auditadas y grants revocables."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import select

from lockus.db.models.core import AuditLog, BreakGlassGrant
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_tenant, make_user

pytestmark = pytest.mark.db


async def test_viewer_denied_and_audited(db, client):
    actor = make_user(db)
    await login_as(client, actor)
    response = await client.post(
        "/api/v1/users",
        headers=csrf_headers(client),
        json={
            "email": "denied@example.invalid",
            "display_name": "Synthetic",
        },
    )
    assert response.status_code == 403 and response.json()["code"] == "forbidden"
    row = db.scalar(select(AuditLog).where(AuditLog.action == "authz.denied"))
    assert row.actor_user_id == actor.id and row.tenant_id == actor.tenant_id


async def test_session_ignores_spoofed_tenant(db, client):
    actor = make_user(db, role="admin")
    foreign = make_user(db)
    await login_as(client, actor)
    response = await client.get("/api/v1/probe", headers={"X-Tenant-Id": str(foreign.tenant_id)})
    assert response.json() == {"tenant_id": str(actor.tenant_id)}
    for method, path, payload in [
        ("GET", f"/api/v1/users/{foreign.id}", None),
        ("PATCH", f"/api/v1/users/{foreign.id}", {"is_active": False}),
        ("POST", f"/api/v1/users/{foreign.id}/revoke-sessions", None),
        ("POST", f"/api/v1/users/{foreign.id}/reset-password", {}),
    ]:
        response = await client.request(method, path, json=payload, headers=csrf_headers(client))
        assert response.status_code == 404


async def test_break_glass_access_audits_each_request_and_revoke(db, client):
    actor = make_user(db, role="super_admin")
    tenant = make_tenant(db)
    admin = make_user(db, tenant, role="admin")
    await login_as(client, actor)
    headers = {"X-Tenant-Id": str(tenant.id)}
    assert (await client.get("/api/v1/probe", headers=headers)).json()[
        "code"
    ] == "break_glass_required"
    response = await client.post(
        "/api/v1/break-glass",
        headers=csrf_headers(client),
        json={
            "tenant_id": str(tenant.id),
            "reason": "Synthetic emergency",
            "minutes": 60,
        },
    )
    assert response.status_code == 201
    grant_id = response.json()["id"]
    for _ in range(2):
        assert (await client.get("/api/v1/probe", headers=headers)).json() == {
            "tenant_id": str(tenant.id)
        }
    access = list(db.scalars(select(AuditLog).where(AuditLog.action == "break_glass.access")))
    assert len(access) == 2 and all(row.actor_user_id == actor.id for row in access)
    await login_as(client, admin)
    visible = await client.get("/api/v1/break-glass")
    assert [g["id"] for g in visible.json()] == [grant_id]
    assert (
        await client.delete(f"/api/v1/break-glass/{grant_id}", headers=csrf_headers(client))
    ).status_code == 204
    await login_as(client, actor)
    assert (await client.get("/api/v1/probe", headers=headers)).json()[
        "code"
    ] == "break_glass_required"


@pytest.mark.parametrize(
    "reason,minutes",
    [("short", 60), ("          ", 60), ("Synthetic reason", 61), ("Synthetic reason", 0)],
)
async def test_grant_validation(db, client, reason, minutes):
    await login_as(client, make_user(db, role="super_admin"))
    response = await client.post(
        "/api/v1/break-glass",
        headers=csrf_headers(client),
        json={
            "tenant_id": str(make_tenant(db).id),
            "reason": reason,
            "minutes": minutes,
        },
    )
    assert response.status_code == 422 and response.json()["code"] == "validation_error"


async def test_other_actor_grant_and_expiry_do_not_authorize(db, client):
    actor = make_user(db, role="super_admin")
    other = make_user(db, role="super_admin")
    tenant = make_tenant(db)
    now = datetime.now(UTC)
    grant = BreakGlassGrant(
        tenant_id=tenant.id,
        granted_to_user_id=other.id,
        reason="Synthetic emergency",
        created_at=now,
        expires_at=now + timedelta(minutes=10),
    )
    db.add(grant)
    db.commit()
    await login_as(client, actor)
    headers = {"X-Tenant-Id": str(tenant.id)}
    assert (await client.get("/api/v1/probe", headers=headers)).status_code == 403
    grant.granted_to_user_id = actor.id
    grant.created_at = now - timedelta(minutes=20)
    grant.expires_at = now - timedelta(minutes=10)
    db.commit()
    assert (await client.get("/api/v1/probe", headers=headers)).status_code == 403


async def test_grant_of_other_tenant_hidden_from_admin(db, client):
    actor = make_user(db, role="super_admin")
    tenant = make_tenant(db)
    await login_as(client, actor)
    grant = await client.post(
        "/api/v1/break-glass",
        headers=csrf_headers(client),
        json={
            "tenant_id": str(tenant.id),
            "reason": "Synthetic emergency",
            "minutes": 5,
        },
    )
    await login_as(client, make_user(db, role="admin"))
    assert (await client.get("/api/v1/break-glass")).json() == []
    response = await client.delete(
        f"/api/v1/break-glass/{grant.json()['id']}", headers=csrf_headers(client)
    )
    assert response.status_code == 404
    assert db.get(BreakGlassGrant, UUID(grant.json()["id"])).revoked_at is None
