"""Copia reversible autenticada; nunca participa en la verificacion de login."""

from cryptography.fernet import Fernet, InvalidToken

from lockus.core.config import get_settings
from lockus.core.problems import Problem


def encrypt_password(password: str) -> str:
    return (
        Fernet(get_settings().PASSWORD_ENCRYPTION_KEY.encode("ascii"))
        .encrypt(password.encode("utf-8"))
        .decode("ascii")
    )


def decrypt_password(encrypted: str) -> str:
    try:
        return (
            Fernet(get_settings().PASSWORD_ENCRYPTION_KEY.encode("ascii"))
            .decrypt(encrypted.encode("ascii"))
            .decode("utf-8")
        )
    except InvalidToken, ValueError, UnicodeError:
        raise Problem(404, "password_not_available") from None
