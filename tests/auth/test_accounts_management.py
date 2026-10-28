"""Contratos de tenants, usuarios y revocacion administrativa."""

from uuid import UUID

import pytest

from lockus.db.models.core import User
from lockus.security.password_vault import decrypt_password
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_tenant, make_user

pytestmark = pytest.mark.db


async def test_tenant_creation_first_admin_and_platform_permissions(db, client):
    actor = make_user(db, role="super_admin")
    await login_as(client, actor)
    created = await client.post(
        "/api/v1/tenants",
        headers=csrf_headers(client),
        json={
            "slug": "synthetic-tenant",
            "name": "Synthetic tenant",
        },
    )
    assert created.status_code == 201
    tenant_id = created.json()["id"]
    assert tenant_id in [t["id"] for t in (await client.get("/api/v1/tenants")).json()]
    admin = await client.post(
        f"/api/v1/tenants/{tenant_id}/admins",
        headers=csrf_headers(client),
        json={
            "email": "first@example.invalid",
            "display_name": "First admin",
            "password": "12345",
        },
    )
    assert admin.status_code == 201
    assert admin.json()["user"]["role"] == "admin"
    user = db.get(User, UUID(admin.json()["user"]["id"]))
    assert user.must_change_password and decrypt_password(user.password_encrypted) == "12345"
    again = await client.post(
        f"/api/v1/tenants/{tenant_id}/admins",
        headers=csrf_headers(client),
        json={
            "email": "another@example.invalid",
            "display_name": "Another admin",
        },
    )
    assert again.status_code == 409
    user.must_change_password = False
    db.commit()
    await login_as(client, user, "12345")
    assert (await client.get("/api/v1/tenants")).status_code == 403
    assert (await client.get("/api/v1/tenants/current")).json()["id"] == tenant_id


@pytest.mark.parametrize(
    "role,permission,status",
    [
        ("viewer", True, 403),
        ("operator", True, 403),
        ("admin", False, 403),
        ("admin", True, 200),
    ],
)
async def test_test_mode_requires_explicit_permission(db, client, role, permission, status):
    actor = make_user(db, role=role, can_use_test_mode=permission)
    await login_as(client, actor)
    response = await client.patch(
        "/api/v1/tenants/current/test-mode", headers=csrf_headers(client), json={"test_mode": True}
    )
    assert response.status_code == status


@pytest.mark.parametrize("action", ["revoke-sessions", "deactivate", "reset-password"])
async def test_admin_revokes_existing_sessions(db, client, action):
    tenant = make_tenant(db)
    actor = make_user(db, tenant, role="admin")
    target = make_user(db, tenant)
    await login_as(client, target)
    token = client.cookies["lockus_session"]
    await login_as(client, actor)
    if action == "deactivate":
        response = await client.patch(
            f"/api/v1/users/{target.id}", headers=csrf_headers(client), json={"is_active": False}
        )
    else:
        response = await client.post(
            f"/api/v1/users/{target.id}/{action}",
            headers=csrf_headers(client),
            json={} if action == "reset-password" else None,
        )
    assert response.status_code in {200, 204}
    client.cookies.clear()
    client.cookies.set("lockus_session", token)
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_create_reset_minimum_password_and_no_hash_response(db, client):
    actor = make_user(db, role="admin")
    await login_as(client, actor)
    for password, status in [("1234", 422), ("12345", 201)]:
        response = await client.post(
            "/api/v1/users",
            headers=csrf_headers(client),
            json={
                "email": "five@example.invalid",
                "display_name": "Synthetic",
                "password": password,
            },
        )
        assert response.status_code == status
        assert "password_hash" not in response.text and "password_encrypted" not in response.text
    target_id = response.json()["user"]["id"]
    invalid = await client.post(
        f"/api/v1/users/{target_id}/reset-password",
        headers=csrf_headers(client),
        json={"password": "1234"},
    )
    assert invalid.status_code == 422
    listed = await client.get("/api/v1/users")
    assert len(listed.json()) == 2 and "password_hash" not in listed.text


async def test_cursor_is_stable_and_scoped(db, client):
    tenant = make_tenant(db)
    actor = make_user(db, tenant, role="admin")
    target = make_user(db, tenant)
    make_user(db)
    await login_as(client, actor)
    first = await client.get("/api/v1/users?limit=1")
    assert first.status_code == 200
    second = await client.get(
        "/api/v1/users",
        params={
            "limit": 1,
            "cursor": first.headers["X-Next-Cursor"],
        },
    )
    assert {first.json()[0]["id"], second.json()[0]["id"]} == {str(actor.id), str(target.id)}
    invalid = await client.get("/api/v1/users?cursor=invalid")
    assert invalid.status_code == 422 and invalid.json()["code"] == "validation_error"


async def test_super_admin_test_mode_requires_grant_and_tenant_suspend_revokes(db, client):
    actor = make_user(db, role="super_admin")
    target = make_user(db)
    await login_as(client, target)
    target_token = client.cookies["lockus_session"]
    await login_as(client, actor)
    headers = {**csrf_headers(client), "X-Tenant-Id": str(target.tenant_id)}
    response = await client.patch(
        "/api/v1/tenants/current/test-mode", headers=headers, json={"test_mode": True}
    )
    assert response.status_code == 403
    grant = await client.post(
        "/api/v1/break-glass",
        headers=csrf_headers(client),
        json={
            "tenant_id": str(target.tenant_id),
            "reason": "Synthetic emergency",
            "minutes": 5,
        },
    )
    assert grant.status_code == 201
    response = await client.patch(
        "/api/v1/tenants/current/test-mode", headers=headers, json={"test_mode": True}
    )
    assert response.status_code == 200 and response.json()["test_mode"] is True
    suspended = await client.patch(
        f"/api/v1/tenants/{target.tenant_id}",
        headers=csrf_headers(client),
        json={"status": "suspended"},
    )
    assert suspended.status_code == 200
    client.cookies.clear()
    client.cookies.set("lockus_session", target_token)
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_duplicate_account_and_tenant_conflicts_are_safe(db, client):
    actor = make_user(db, role="super_admin")
    await login_as(client, actor)
    payload = {"slug": "duplicate-tenant", "name": "Synthetic"}
    assert (
        await client.post("/api/v1/tenants", headers=csrf_headers(client), json=payload)
    ).status_code == 201
    conflict = await client.post("/api/v1/tenants", headers=csrf_headers(client), json=payload)
    assert conflict.status_code == 409 and conflict.json()["code"] == "conflict"
    assert "INSERT" not in conflict.text
