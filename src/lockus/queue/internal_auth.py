"""Autenticacion interna compartida u OIDC con certificados cacheados."""

import hmac
import re
from functools import lru_cache
from threading import Lock
from time import monotonic
from typing import cast

import httpx2
from fastapi import Request
from google.auth import jwt

from lockus.core.config import get_settings
from lockus.core.problems import Problem

CERTS_URL = "https://www.googleapis.com/oauth2/v1/certs"


class CertificateCache:
    def __init__(self, transport: httpx2.BaseTransport | None = None) -> None:
        self._transport = transport
        self._certs: dict[str, str] = {}
        self._expires = 0.0
        self._lock = Lock()

    def get(self) -> dict[str, str]:
        with self._lock:
            if self._certs and monotonic() < self._expires:
                return self._certs
            with httpx2.Client(transport=self._transport, timeout=5) as client:
                response = client.get(CERTS_URL)
                response.raise_for_status()
                body: object = response.json()
            if (
                not isinstance(body, dict)
                or not body
                or not all(
                    isinstance(key, str) and isinstance(value, str) for key, value in body.items()
                )
            ):
                raise ValueError("Invalid certificates")
            max_age = re.search(
                r"(?:^|,)\s*max-age=(\d+)", response.headers.get("cache-control", "")
            )
            ttl = min(int(max_age[1]), 3600) if max_age else 300
            self._certs = cast(dict[str, str], body)
            self._expires = monotonic() + ttl
            return self._certs


@lru_cache(maxsize=1)
def get_certificate_cache() -> CertificateCache:
    return CertificateCache()


def require_internal_caller(request: Request) -> None:
    config = get_settings()
    if config.INTERNAL_AUTH_MODE == "shared_secret":
        token = request.headers.get("X-Internal-Token", "")
        if config.INTERNAL_DEV_TOKEN and hmac.compare_digest(
            token.encode(), config.INTERNAL_DEV_TOKEN.encode()
        ):
            return
        raise Problem(401, "unauthorized")
    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if (
        scheme.lower() != "bearer"
        or not token
        or not config.INTERNAL_OIDC_AUDIENCE
        or not config.INTERNAL_OIDC_SERVICE_ACCOUNT
    ):
        raise Problem(401, "unauthorized")
    try:
        header = jwt.decode_header(token)  # type: ignore[no-untyped-call]
        if header.get("alg") != "RS256":
            raise ValueError("Invalid algorithm")
        claims = jwt.decode(  # type: ignore[no-untyped-call]
            token, certs=get_certificate_cache().get(), audience=config.INTERNAL_OIDC_AUDIENCE
        )
        if (
            claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com")
            or claims.get("email") != config.INTERNAL_OIDC_SERVICE_ACCOUNT
            or claims.get("email_verified") is not True
            or not claims.get("sub")
        ):
            raise ValueError("Invalid identity")
    except Exception:
        # Fallo cerrado, incluidos certificados no disponibles; nunca exponer el token.
        raise Problem(401, "unauthorized") from None
