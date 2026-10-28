"""Permisos, auditoria, cifrado autenticado y ausencia de fugas al revelar."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from lockus.db.models.core import AuditLog, BreakGlassGrant
from lockus.security.password_vault import decrypt_password, encrypt_password
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_tenant, make_user

pytestmark = pytest.mark.db


@pytest.mark.parametrize("role,status", [("viewer", 403), ("operator", 403), ("admin", 200)])
async def test_role_permissions(db, client, role, status):
    tenant = make_tenant(db)
    actor = make_user(db, tenant, role=role)
    target = make_user(db, tenant)
    await login_as(client, actor)
    response = await client.get(f"/api/v1/users/{target.id}/password")
    assert response.status_code == status
    if status == 403:
        assert response.json()["code"] == "forbidden"
        assert db.scalar(select(AuditLog).where(AuditLog.action == "authz.denied"))


@pytest.mark.parametrize("target_role,status", [("operator", 200), ("viewer", 200), ("admin", 403)])
async def test_admin_target_role_and_tenant(db, client, target_role, status):
    tenant = make_tenant(db)
    actor = make_user(db, tenant, role="admin")
    target = make_user(db, tenant, role=target_role)
    foreign = make_user(db)
    await login_as(client, actor)
    assert (await client.get(f"/api/v1/users/{target.id}/password")).status_code == status
    other = await client.get(f"/api/v1/users/{foreign.id}/password")
    assert other.status_code == 404 and other.json()["code"] == "not_found"
    assert (await client.get(f"/api/v1/users/{actor.id}/password")).status_code == 403


async def test_reveal_audit_no_store_and_no_logs(db, client, capsys, caplog):
    tenant = make_tenant(db)
    actor = make_user(db, tenant, role="admin")
    secret = "synthetic-visible-password-492"
    target = make_user(db, tenant, password=secret)
    await login_as(client, actor)
    for _ in range(2):
        response = await client.get(f"/api/v1/users/{target.id}/password")
        assert response.status_code == 200 and response.json() == {"password": secret}
        assert response.headers["Cache-Control"] == "no-store"
    rows = list(db.scalars(select(AuditLog).where(AuditLog.action == "user.password_revealed")))
    assert len(rows) == 2
    assert all(
        row.actor_user_id == actor.id
        and row.entity_id == str(target.id)
        and row.tenant_id == tenant.id
        for row in rows
    )
    assert all(secret not in str(row.detail) for row in rows)
    logs = capsys.readouterr()
    assert "request.completed" in logs.out
    assert secret not in logs.out + logs.err + caplog.text
    assert secret not in target.password_encrypted


@pytest.mark.parametrize("copy", [None, "tampered"])
async def test_copy_not_available(db, client, copy):
    tenant = make_tenant(db)
    actor = make_user(db, tenant, role="admin")
    target = make_user(db, tenant)
    target.password_encrypted = copy
    db.commit()
    await login_as(client, actor)
    response = await client.get(f"/api/v1/users/{target.id}/password")
    assert response.status_code == 404 and response.json()["code"] == "password_not_available"
    assert not db.scalar(select(AuditLog).where(AuditLog.action == "user.password_revealed"))


async def test_super_admin_needs_grant_on_target_tenant(db, client):
    actor = make_user(db, role="super_admin")
    target = make_user(db, role="admin")
    foreign = make_user(db)
    await login_as(client, actor)
    path = f"/api/v1/users/{target.id}/password"
    assert (await client.get(path)).json()["code"] == "break_glass_required"
    grant = await client.post(
        "/api/v1/break-glass",
        headers=csrf_headers(client),
        json={
            "tenant_id": str(target.tenant_id),
            "reason": "Synthetic access request",
            "minutes": 60,
        },
    )
    assert grant.status_code == 201
    headers = {"X-Tenant-Id": str(target.tenant_id)}
    assert (await client.get(path)).json()["code"] == "break_glass_required"
    assert (await client.get(path, headers=headers)).status_code == 200
    assert (
        await client.get(
            f"/api/v1/users/{foreign.id}/password",
            headers={
                "X-Tenant-Id": str(target.tenant_id),
            },
        )
    ).status_code == 404
    row = db.scalar(select(BreakGlassGrant))
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    row.created_at = row.expires_at - timedelta(minutes=10)
    db.commit()
    assert (await client.get(path, headers=headers)).json()["code"] == "break_glass_required"


async def test_super_admin_reveals_global_user_without_grant(db, client):
    actor = make_user(db, role="super_admin")
    target = make_user(db, role="super_admin")
    await login_as(client, actor)
    assert (await client.get(f"/api/v1/users/{target.id}/password")).json() == {"password": "abcde"}


async def test_only_argon_hash_authenticates_not_encrypted_copy(db, client):
    user = make_user(db)
    user.password_encrypted = encrypt_password("other-password")
    db.commit()
    failed = await client.post(
        "/api/v1/auth/login",
        json={
            "email": user.email,
            "password": "other-password",
        },
    )
    assert failed.status_code == 401 and failed.json()["code"] == "invalid_credentials"
    await login_as(client, user, "abcde")
    user.password_encrypted = None
    db.commit()
    await login_as(client, user, "abcde")


async def test_create_and_reset_store_delivered_temporary_password(db, client):
    actor = make_user(db, role="admin")
    await login_as(client, actor)
    created = await client.post(
        "/api/v1/users",
        headers=csrf_headers(client),
        json={
            "email": "temporary@example.invalid",
            "display_name": "Synthetic",
            "role": "operator",
        },
    )
    assert created.status_code == 201 and created.headers["Cache-Control"] == "no-store"
    target_id = created.json()["user"]["id"]
    revealed = await client.get(f"/api/v1/users/{target_id}/password")
    assert revealed.json()["password"] == created.json()["temporary_password"]
    for supplied in [None, "12345"]:
        reset = await client.post(
            f"/api/v1/users/{target_id}/reset-password",
            headers=csrf_headers(client),
            json={"password": supplied},
        )
        assert reset.status_code == 200 and reset.headers["Cache-Control"] == "no-store"
        revealed = await client.get(f"/api/v1/users/{target_id}/password")
        assert revealed.json()["password"] == reset.json()["temporary_password"]
    assert decrypt_password(encrypt_password("12345")) == "12345"
