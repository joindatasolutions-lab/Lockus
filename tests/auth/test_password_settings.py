"""Claves ficticias solo en local/test; cloud valida presencia y formato sin fugas."""

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError

from lockus.core.config import Settings
from lockus.security.passwords import MIN_PASSWORD_LENGTH, verify_password


@pytest.mark.parametrize("environment", ["local", "test"])
def test_fictional_default_is_valid_and_hidden(environment):
    settings = Settings(_env_file=None, ENVIRONMENT=environment)
    Fernet(settings.PASSWORD_ENCRYPTION_KEY.encode())
    assert settings.PASSWORD_ENCRYPTION_KEY not in repr(settings)
    assert MIN_PASSWORD_LENGTH == 5


@pytest.mark.parametrize("key", [None, "", "invalid-secret-key"])
def test_cloud_requires_valid_explicit_key(key):
    values = {} if key is None else {"PASSWORD_ENCRYPTION_KEY": key}
    with pytest.raises(ValidationError) as error:
        Settings(
            _env_file=None,
            ENVIRONMENT="cloud",
            COOKIE_SECURE=True,
            INTERNAL_AUTH_MODE="oidc",
            **values,
        )
    assert "PASSWORD_ENCRYPTION_KEY" in str(error.value)
    assert "invalid-secret-key" not in str(error.value)


def test_cloud_valid_key_is_hidden():
    key = Fernet.generate_key().decode()
    settings = Settings(
        _env_file=None,
        ENVIRONMENT="cloud",
        COOKIE_SECURE=True,
        INTERNAL_AUTH_MODE="oidc",
        PASSWORD_ENCRYPTION_KEY=key,
    )
    assert key not in repr(settings)


@pytest.mark.parametrize("encoded", [None, "", "invalid-hash"])
def test_missing_or_corrupt_hash_cannot_authenticate_with_dummy_password(encoded):
    assert not verify_password(encoded, "fictitious-unknown-user")
