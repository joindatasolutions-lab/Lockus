"""CLI idempotente con la politica unica de 5 caracteres y sin salidas sensibles."""

import subprocess

import pytest
from sqlalchemy import select

from lockus.core.config import child_env
from lockus.db.models.core import User
from lockus.security.password_vault import decrypt_password
from lockus.security.passwords import hasher

pytestmark = pytest.mark.db


def test_bootstrap_twice(db, clean_db):
    password = "12345"
    env = child_env(
        {
            "ENVIRONMENT": "test",
            "DATABASE_URL": clean_db,
            "CLOUDSQL_INSTANCE_CONNECTION_NAME": "",
            "BOOTSTRAP_SUPER_ADMIN_EMAIL": "bootstrap@example.invalid",
            "BOOTSTRAP_SUPER_ADMIN_PASSWORD": password,
        }
    )
    for _ in range(2):
        result = subprocess.run(
            ["uv", "run", "lockus", "bootstrap-super-admin"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stderr
        assert password not in result.stdout + result.stderr
    users = list(db.scalars(select(User).where(User.role == "super_admin")))
    assert len(users) == 1
    user = users[0]
    assert user.tenant_id is None and hasher.verify(user.password_hash, password)
    assert decrypt_password(user.password_encrypted) == password


def test_bootstrap_rejects_short_without_printing(db, clean_db):
    result = subprocess.run(
        ["uv", "run", "lockus", "bootstrap-super-admin"],
        env=child_env(
            {
                "ENVIRONMENT": "test",
                "DATABASE_URL": clean_db,
                "CLOUDSQL_INSTANCE_CONNECTION_NAME": "",
                "BOOTSTRAP_SUPER_ADMIN_EMAIL": "bootstrap@example.invalid",
                "BOOTSTRAP_SUPER_ADMIN_PASSWORD": "1234",
            }
        ),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "1234" not in result.stdout + result.stderr
    assert not list(db.scalars(select(User)))
