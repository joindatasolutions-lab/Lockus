"""Contrato de login, hashes, expiracion y cambio obligatorio."""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from argon2 import PasswordHasher
from sqlalchemy import select

from lockus.db.models.core import Session as LoginSession
from lockus.db.models.core import User
from lockus.security.csrf import token_hash
from lockus.security.password_vault import decrypt_password
from lockus.security.passwords import hasher
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_tenant, make_user

pytestmark = pytest.mark.db


async def test_login_cookie_hashes_and_normalization(db, client):
    user = make_user(db)
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": user.email.upper(),
            "password": "abcde",
        },
    )
    assert response.status_code == 200
    assert response.json()["user"]["id"] == str(user.id)
    cookies = response.headers.get_list("set-cookie")
    session_cookie = next(c for c in cookies if c.startswith("lockus_session="))
    csrf_cookie = next(c for c in cookies if c.startswith("lockus_csrf="))
    for value in (session_cookie, csrf_cookie):
        assert "Secure" in value and "SameSite=lax" in value and "Path=/" in value
    assert "HttpOnly" in session_cookie and "HttpOnly" not in csrf_cookie
    session = db.scalar(select(LoginSession))
    assert session.token_hash == token_hash(client.cookies["lockus_session"])
    assert session.csrf_hash == token_hash(client.cookies["lockus_csrf"])
    assert session.token_hash != client.cookies["lockus_session"].encode()
    assert (await client.get("/api/v1/auth/me")).status_code == 200


@pytest.mark.parametrize("unknown", [False, True])
async def test_invalid_credentials_use_dummy_verification(db, client, unknown):
    user = make_user(db)
    with patch("lockus.security.passwords.hasher", wraps=hasher) as mocked_hasher:
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "unknown@example.invalid" if unknown else user.email,
                "password": "wrong",
            },
        )
        mocked_hasher.verify.assert_called_once()
    assert response.status_code == 401 and response.json()["code"] == "invalid_credentials"


async def test_rehash_on_success(db, client):
    user = make_user(db)
    user.password_hash = PasswordHasher(time_cost=1).hash("abcde")
    db.commit()
    previous = user.password_hash
    await login_as(client, user)
    db.refresh(user)
    assert user.password_hash != previous
    assert not hasher.check_needs_rehash(user.password_hash)


@pytest.mark.parametrize("state", ["idle", "absolute", "revoked", "inactive", "suspended"])
async def test_invalidated_session(db, client, state):
    tenant = make_tenant(db)
    user = make_user(db, tenant)
    await login_as(client, user)
    session = db.scalar(select(LoginSession))
    past = datetime.now(UTC) - timedelta(seconds=1)
    if state == "idle":
        session.idle_expires_at = past
    elif state == "absolute":
        session.absolute_expires_at = past
    elif state == "revoked":
        session.revoked_at = past
    elif state == "inactive":
        user.is_active = False
    else:
        tenant.status = "suspended"
    db.commit()
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


async def test_logout_revokes_token(db, client):
    await login_as(client, make_user(db))
    token = client.cookies["lockus_session"]
    assert (
        await client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    ).status_code == 204
    client.cookies.set("lockus_session", token)
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_change_password_encryption_and_revokes_all(db, client):
    user = make_user(db, must_change_password=True)
    await login_as(client, user)
    assert (await client.get("/api/v1/probe")).json()["code"] == "password_change_required"
    assert (await client.get("/api/v1/auth/me")).status_code == 200
    response = await client.post(
        "/api/v1/auth/change-password",
        headers=csrf_headers(client),
        json={
            "current_password": "abcde",
            "new_password": "12345",
        },
    )
    assert response.status_code == 204
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    db.refresh(user)
    assert not user.must_change_password and decrypt_password(user.password_encrypted) == "12345"
    assert hasher.verify(user.password_hash, "12345")
    await login_as(client, user, "12345")


@pytest.mark.parametrize(
    "path,payload",
    [
        ("login", {"email": "fake@example.invalid", "password": "1234"}),
        ("change-password", {"current_password": "abcde", "new_password": "1234"}),
    ],
)
async def test_minimum_five_validation(db, client, path, payload):
    await login_as(client, make_user(db))
    response = await client.post(f"/api/v1/auth/{path}", json=payload, headers=csrf_headers(client))
    assert response.status_code == 422 and response.json()["code"] == "validation_error"
    assert "1234" not in response.text


async def test_login_inactive_or_suspended_uses_generic_error(db, client):
    tenant = make_tenant(db, status="suspended")
    user = make_user(db, tenant)
    response = await client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": "abcde"}
    )
    assert response.status_code == 401 and response.json()["code"] == "invalid_credentials"
    assert db.scalar(select(User).where(User.id == user.id)).last_login_at is None
