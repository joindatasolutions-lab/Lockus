"""Read-only boundary and credential redaction tests, with no network."""

import json
from urllib.parse import parse_qs

import httpx2
import pytest

from lockus.integrations.wialon.client import HttpWialonClient, ReadOnlyViolation
from lockus.integrations.wialon.redact import redact


def test_allowlist_login_and_relogin(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("WIALON_TEST_SECRET", "synthetic-secret")
    requests: list[dict[str, list[str]]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        data = parse_qs(request.content.decode())
        requests.append(data)
        if data["svc"] == ["token/login"]:
            return httpx2.Response(200, json={"eid": "synthetic-session", "host": "fake"})
        return httpx2.Response(200, json={"items": []})

    client = HttpWialonClient(
        "https://synthetic.invalid", "WIALON_TEST_SECRET", httpx2.MockTransport(handler)
    )
    with pytest.raises(ReadOnlyViolation):
        client.request("unit/update", {})
    assert requests == []
    client.request("core/search_items", {})
    assert json.loads(requests[0]["params"][0]) == {"token": "synthetic-secret"}
    assert client.host == "fake"
    client._last_request -= 271
    client.request("core/search_item", {})
    assert [item["svc"][0] for item in requests] == [
        "token/login",
        "core/search_items",
        "token/login",
        "core/search_item",
    ]
    assert "synthetic-secret" not in caplog.text
    client.close()


def test_redacts_nested_credentials() -> None:
    assert redact({"token": "secret", "nested": [{"eid": "x", "sid": "y", "at": "z"}]}) == {
        "token": "[REDACTED]",
        "nested": [{"eid": "[REDACTED]", "sid": "[REDACTED]", "at": "[REDACTED]"}],
    }


def test_auth_hash_exchange_is_read_only_and_never_retries(
    caplog: pytest.LogCaptureFixture,
) -> None:
    credential = "synthetic-private-hash"
    calls: list[dict[str, list[str]]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        data = parse_qs(request.content.decode(), keep_blank_values=True)
        calls.append(data)
        assert data["svc"] == ["core/use_auth_hash"]
        assert json.loads(data["params"][0]) == {"authHash": credential}
        assert data["sid"] == [""]
        if len(calls) == 1:
            return httpx2.Response(200, json={"eid": "synthetic-session", "echo": credential})
        raise httpx2.ReadTimeout(f"provider echoed {credential}")

    client = HttpWialonClient("https://synthetic.invalid", "", httpx2.MockTransport(handler))
    try:
        assert client.login_with_auth_hash(credential)["echo"] == "[REDACTED]"
        with pytest.raises(ReadOnlyViolation):
            client.request("unit/update", {})
        with pytest.raises(ValueError, match="^Invalid Wialon login response$"):
            client.login_with_auth_hash(credential)
        assert len(calls) == 2
        assert credential not in caplog.text
    finally:
        client.close()
