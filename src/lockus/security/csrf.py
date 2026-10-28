"""Doble envio ligado al hash CSRF de la sesion."""

import hashlib
import hmac

from fastapi import Request

from lockus.core.problems import Problem


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def check_csrf(request: Request, expected: bytes) -> None:
    cookie = request.cookies.get("lockus_csrf", "")
    header = request.headers.get("X-CSRF-Token", "")
    if (
        not cookie
        or not header
        or not hmac.compare_digest(cookie, header)
        or not hmac.compare_digest(token_hash(header), expected)
    ):
        raise Problem(403, "csrf_failed")
