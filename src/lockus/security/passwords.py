"""Politica unica de contrasenas y verificacion Argon2id."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from lockus.core.problems import Problem

MIN_PASSWORD_LENGTH = 5
hasher = PasswordHasher()
_DUMMY_HASH = hasher.hash("fictitious-unknown-user")


def validate_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise Problem(422, "password_too_short")
    return password


def hash_password(password: str) -> str:
    return hasher.hash(validate_password(password))


def verify_password(encoded: str | None, password: str) -> bool:
    try:
        valid = hasher.verify(encoded or _DUMMY_HASH, password)
    except VerificationError, InvalidHashError:
        return False
    return valid and bool(encoded)
