"""CSRF ligado a sesion y limites persistentes de login."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from lockus.core.config import get_settings
from lockus.db.models.core import LoginAttempt, User
from tests.support.client import csrf_headers, login_as
from tests.support.factories import make_user

pytestmark = pytest.mark.db


@pytest.mark.parametrize("mode", ["missing", "wrong", "cookie_and_header_forged", "other_session"])
async def test_csrf_rejection_changes_nothing(db, client, mode):
    user = make_user(db, role="admin")
    await login_as(client, user)
    headers = {}
    if mode == "wrong":
        headers = {"X-CSRF-Token": "wrong"}
    elif mode == "cookie_and_header_forged":
        client.cookies.clear()
        # Conservar el token de sesion, cambiar solo CSRF.
        await login_as(client, user)
        client.cookies.set("lockus_csrf", "forged", domain="test.local", path="/")
        headers = {"X-CSRF-Token": "forged"}
    elif mode == "other_session":
        previous = client.cookies["lockus_csrf"]
        await login_as(client, user)
        headers = {"X-CSRF-Token": previous}
    response = await client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "new@example.invalid",
            "display_name": "Synthetic",
        },
    )
    assert response.status_code == 403 and response.json()["code"] == "csrf_failed"
    assert db.scalar(select(func.count()).select_from(User)) == 1


async def test_csrf_success(db, client):
    await login_as(client, make_user(db, role="admin"))
    response = await client.post(
        "/api/v1/users",
        headers=csrf_headers(client),
        json={
            "email": "new@example.invalid",
            "display_name": "Synthetic",
            "password": "12345",
        },
    )
    assert response.status_code == 201


async def test_email_throttle_blocks_even_correct_password(db, client):
    user = make_user(db)
    for _ in range(get_settings().LOGIN_MAX_FAILURES):
        response = await client.post(
            "/api/v1/auth/login",
            json={
                "email": user.email.upper(),
                "password": "wrong",
            },
        )
        assert response.status_code == 401
    response = await client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": "abcde"}
    )
    assert response.status_code == 429 and response.json()["code"] == "too_many_attempts"
    assert 1 <= int(response.headers["Retry-After"]) <= get_settings().LOGIN_WINDOW_SECONDS


async def test_ip_throttle_and_window_expiration(db, client):
    user = make_user(db)
    db.add_all(
        LoginAttempt(email_lower=f"missing{i}@example.invalid", ip="127.0.0.1", succeeded=False)
        for i in range(20)
    )
    db.commit()
    response = await client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": "abcde"}
    )
    assert response.status_code == 429
    for attempt in db.scalars(select(LoginAttempt)):
        attempt.attempted_at = datetime.now(UTC) - timedelta(
            seconds=get_settings().LOGIN_WINDOW_SECONDS + 1
        )
    db.commit()
    await login_as(client, user)
