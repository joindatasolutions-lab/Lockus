"""Respaldo del cuerpo después de autenticar el webhook."""

import base64
import json
import uuid

import pytest
from sqlalchemy.exc import SQLAlchemyError

import lockus.services.ingress as ingress
from lockus.core.config import get_settings
from lockus.core.problems import Problem
from lockus.queue.pubsub import get_publisher
from lockus.queue.pubsub.fake import FakePublisher
from tests.support.client import make_client


@pytest.fixture(autouse=True)
def clear_cache() -> None:
    ingress._auth_cache.clear()


@pytest.mark.asyncio
async def test_persistence_outage_and_failed_publisher(monkeypatch: pytest.MonkeyPatch) -> None:
    tenant_id, integration_id = uuid.uuid7(), uuid.uuid7()
    monkeypatch.setattr(ingress, "authenticate", lambda *_: (tenant_id, integration_id))

    def broken(*args: object, **kwargs: object) -> None:
        raise SQLAlchemyError("injected")

    monkeypatch.setattr(ingress, "persist", broken)
    publisher = get_publisher()
    assert isinstance(publisher, FakePublisher)
    publisher.messages.clear()
    async with make_client(ingress.app) as client:
        path = f"/webhooks/wialon/{integration_id}"
        response = await client.post(path, content=b"raw")
        assert response.status_code == 200
        message = publisher.messages[-1]
        assert message.topic == get_settings().PUBSUB_TOPIC_INBOUND_RAW
        assert base64.b64decode(json.loads(message.data)["body_base64"]) == b"raw"
        monkeypatch.setattr(publisher, "publish", broken)
        assert (await client.post(path, content=b"raw")).status_code == 503


@pytest.mark.asyncio
async def test_authentication_outage_uses_only_valid_stale_cache(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tenant_id, integration_id = uuid.uuid7(), uuid.uuid7()
    monkeypatch.setattr(ingress, "authenticate", lambda *_: (tenant_id, integration_id))
    monkeypatch.setattr(ingress, "persist", lambda *_: uuid.uuid7())
    publisher = get_publisher()
    assert isinstance(publisher, FakePublisher)
    publisher.messages.clear()

    def broken(*args: object, **kwargs: object) -> None:
        raise SQLAlchemyError("injected")

    async with make_client(ingress.app) as client:
        path = f"/webhooks/wialon/{integration_id}"
        assert (await client.post(path, params={"k": "right"}, content=b"warm")).status_code == 200
        monkeypatch.setattr(ingress, "authenticate", broken)
        cache_key = (integration_id, ingress.hashlib.sha256(b"right").digest())
        ingress._auth_cache[cache_key] = (tenant_id, integration_id, ingress.time.monotonic() - 1)
        assert (await client.post(path, params={"k": "wrong"}, content=b"raw")).status_code == 503
        response = await client.post(path, params={"k": "right"}, content=b"raw")
        assert response.status_code == 200
        message = publisher.messages[-1]
        assert message.topic == get_settings().PUBSUB_TOPIC_INBOUND_RAW
        assert base64.b64decode(json.loads(message.data)["body_base64"]) == b"raw"
        monkeypatch.setattr(publisher, "publish", broken)
        assert (await client.post(path, params={"k": "right"}, content=b"raw")).status_code == 503
        ingress._auth_cache[cache_key] = (
            tenant_id,
            integration_id,
            ingress.time.monotonic() - ingress.STALE_AUTH_SECONDS - 1,
        )
        assert (await client.post(path, params={"k": "right"}, content=b"raw")).status_code == 503


@pytest.mark.asyncio
async def test_cache_only_stores_successful_authentication(monkeypatch: pytest.MonkeyPatch) -> None:
    tenant_id, integration_id = uuid.uuid7(), uuid.uuid7()
    calls: list[str] = []

    def authenticate(identifier: uuid.UUID, key: str) -> tuple[uuid.UUID, uuid.UUID]:
        calls.append(key)
        if key != "right":
            raise Problem(401, "unauthorized")
        return tenant_id, identifier

    monkeypatch.setattr(ingress, "authenticate", authenticate)
    monkeypatch.setattr(ingress, "persist", lambda *_: uuid.uuid7())
    async with make_client(ingress.app) as client:
        path = f"/webhooks/wialon/{integration_id}"
        assert (await client.post(path, params={"k": "right"})).status_code == 200
        assert (await client.post(path, params={"k": "right"})).status_code == 200
        assert (await client.post(path, params={"k": "wrong"})).status_code == 401
        assert (await client.post(path, params={"k": "wrong"})).status_code == 401
    assert calls == ["right", "wrong", "wrong"]
    assert len(ingress._auth_cache) == 1
