"""Read-only Wialon protocol and HTTP adapter."""

import json
import threading
import time
from collections.abc import Iterator
from typing import Protocol, cast

import httpx2
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_random_exponential

from lockus.core.config import resolve_secret

ALLOWED_SERVICES = {
    "core/use_auth_hash",
    "token/login",
    "core/search_items",
    "core/search_item",
    "core/logout",
}
IDEMPOTENT_SERVICES = {"token/login", "core/search_items", "core/search_item"}


class ReadOnlyViolation(ValueError):
    """A service outside the read-only allowlist was requested."""


def _remove_token(value: object, token: str) -> object:
    if isinstance(value, str):
        return value.replace(token, "[REDACTED]") if token else value
    if isinstance(value, list):
        return [_remove_token(item, token) for item in value]
    if isinstance(value, dict):
        return {key: _remove_token(item, token) for key, item in value.items()}
    return value


class WialonClient(Protocol):
    def login(self) -> dict[str, object]: ...

    def request(self, svc: str, params: dict[str, object]) -> dict[str, object]: ...


class HttpWialonClient:
    def __init__(
        self, base_url: str, secret_ref: str, transport: httpx2.BaseTransport | None = None
    ) -> None:
        self._client = httpx2.Client(transport=transport, trust_env=False, timeout=10)
        self._url = base_url.rstrip("/") + "/wialon/ajax.html"
        self._secret_ref = secret_ref
        self._sid = ""
        self._token = ""
        self._user_session = False
        self.host = ""
        self._last_request = 0.0
        self._semaphore = threading.BoundedSemaphore(10)
        self._login_lock = threading.Lock()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_random_exponential(multiplier=0.1, max=1),
        retry=retry_if_exception_type(httpx2.TransportError),
        reraise=True,
    )
    def _read(self, svc: str, params: dict[str, object], sid: str) -> dict[str, object]:
        return self._post(svc, params, sid)

    def _post(self, svc: str, params: dict[str, object], sid: str) -> dict[str, object]:
        with self._semaphore:
            response = self._client.post(
                self._url, data={"svc": svc, "params": json.dumps(params), "sid": sid}
            )
            response.raise_for_status()
            result = response.json()
            if not isinstance(result, dict):
                raise ValueError("Invalid Wialon response")
            self._last_request = time.monotonic()
            return cast(dict[str, object], _remove_token(result, self._token))

    def login(self) -> dict[str, object]:
        if self._user_session:
            raise ValueError("Wialon user session cannot switch identities")
        return self._login(resolve_secret(self._secret_ref))

    def login_with_token(self, token: str) -> dict[str, object]:
        self._user_session = True
        return self._login(token)

    def login_with_auth_hash(self, auth_hash: str) -> dict[str, object]:
        self._user_session = True
        self._sid = ""
        self._token = auth_hash
        try:
            result = self._post("core/use_auth_hash", {"authHash": auth_hash}, "")
            return self._accept_login(result)
        except Exception:  # noqa: BLE001 - provider exceptions can contain the credential.
            raise ValueError("Invalid Wialon login response") from None

    def _login(self, token: str) -> dict[str, object]:
        self._sid = ""
        self._token = token
        result = self._read("token/login", {"token": self._token}, "")
        return self._accept_login(result)

    def _accept_login(self, result: dict[str, object]) -> dict[str, object]:
        eid = result.get("eid")
        if not isinstance(eid, str) or not eid:
            raise ValueError("Invalid Wialon login response")
        self._sid = eid
        self.host = str(result.get("host", ""))
        return result

    def request(self, svc: str, params: dict[str, object]) -> dict[str, object]:
        if svc not in ALLOWED_SERVICES:
            raise ReadOnlyViolation("Wialon service is not allowed")
        if svc == "core/use_auth_hash":
            auth_hash = params.get("authHash")
            if not isinstance(auth_hash, str) or not auth_hash:
                raise ValueError("Invalid Wialon login response")
            return self.login_with_auth_hash(auth_hash)
        if svc == "token/login":
            return self.login()
        with self._login_lock:
            if not self._sid or (
                svc != "core/logout" and time.monotonic() - self._last_request > 270
            ):
                if self._user_session:
                    raise ValueError("Wialon user session is unavailable")
                self.login()
            sid = self._sid
        if svc in IDEMPOTENT_SERVICES:
            return self._read(svc, params, sid)
        result = self._post(svc, params, sid)
        self._sid = ""
        return result

    def close(self) -> None:
        self._token = ""
        self._sid = ""
        self._client.close()


def search_pages(client: WialonClient, item_type: str, flags: int) -> Iterator[dict[str, object]]:
    start = 0
    while True:
        response = client.request(
            "core/search_items",
            {
                "spec": {
                    "itemsType": item_type,
                    "propName": "sys_name",
                    "propValueMask": "*",
                    "sortType": "sys_name",
                },
                "force": 1,
                "flags": flags,
                "from": start,
                "to": start + 99,
            },
        )
        items = response.get("items")
        if not isinstance(items, list):
            raise ValueError("Invalid Wialon items")
        yield response
        start += len(items)
        total = response.get("totalItemsCount")
        if not items or (isinstance(total, int) and start >= total):
            return
        if total is None and len(items) < 100:
            return
