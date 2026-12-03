"""Ingreso autenticado de notificaciones Wialon."""

import base64
import hashlib
import hmac
import json
import threading
import time
import uuid
from contextlib import suppress
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from lockus.core.config import get_settings, resolve_secret
from lockus.core.problems import Problem
from lockus.db.models.capture import WialonRawPayload
from lockus.db.models.queue import InboxEvent
from lockus.db.models.wialon import WialonIntegration
from lockus.db.session import session_scope
from lockus.queue.inbox import enqueue
from lockus.queue.pubsub import Publisher, get_publisher
from lockus.services.app_factory import create_app
from lockus.services.meta_ingress import router as meta_router
from lockus.services.wialon_access_return import router as wialon_access_router

router = APIRouter()
MAX_BODY = 1024 * 1024
STALE_AUTH_SECONDS = 3600
_auth_cache: dict[tuple[uuid.UUID, bytes], tuple[uuid.UUID, uuid.UUID, float]] = {}
_auth_cache_lock = threading.Lock()


def cached_authenticate(integration_id: uuid.UUID, key: str) -> tuple[uuid.UUID, uuid.UUID, bool]:
    """Solo una autenticacion exitosa puede habilitar el respaldo sin BD."""
    cache_key = (integration_id, hashlib.sha256(key.encode()).digest())
    now = time.monotonic()
    with _auth_cache_lock:
        cached = _auth_cache.get(cache_key)
        if cached and now < cached[2]:
            return cached[0], cached[1], False
    try:
        tenant_id, resolved_id = authenticate(integration_id, key)
    except SQLAlchemyError:
        if cached and now < cached[2] + STALE_AUTH_SECONDS:
            return cached[0], cached[1], True
        raise
    except Problem:
        with _auth_cache_lock:
            _auth_cache.pop(cache_key, None)
        raise
    with _auth_cache_lock:
        # Limita el crecimiento y descarta entradas inutilizables.
        if len(_auth_cache) >= 4096:
            _auth_cache.clear()
        _auth_cache[cache_key] = (
            tenant_id,
            resolved_id,
            time.monotonic() + get_settings().INGRESS_AUTH_CACHE_SECONDS,
        )
    return tenant_id, resolved_id, False


def authenticate(integration_id: uuid.UUID, key: str) -> tuple[uuid.UUID, uuid.UUID]:
    with session_scope() as session:
        integration = session.scalar(
            select(WialonIntegration).where(WialonIntegration.id == integration_id)
        )
        if integration is None or integration.status != "active":
            raise Problem(401, "unauthorized")
        try:
            secret = resolve_secret(integration.webhook_secret_ref)
        except ValueError:
            raise Problem(401, "unauthorized") from None
        if not hmac.compare_digest(key.encode(), secret.encode()):
            raise Problem(401, "unauthorized")
        return integration.tenant_id, integration.id


def canonical_body(body: bytes, content_type: str) -> bytes:
    """Estabiliza el hash de JSON equivalente y conserva el crudo para otros formatos."""
    if content_type.split(";", 1)[0].strip().lower() == "application/json":
        try:
            value = json.loads(body)
            return json.dumps(
                value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
            ).encode("utf-8")
        except ValueError, UnicodeDecodeError:
            pass
    return body


def persist(
    tenant_id: uuid.UUID,
    integration_id: uuid.UUID,
    body: bytes,
    content_type: str,
    method: str = "POST",
    query: dict[str, str] | None = None,
) -> uuid.UUID:
    query = query or {}
    digest = hashlib.sha256(
        json.dumps([str(integration_id), method, query], sort_keys=True).encode()
        + canonical_body(body, content_type)
    ).hexdigest()
    encoded = base64.b64encode(body).decode("ascii")
    capture = {
        "body_base64": encoded,
        "content_type": content_type,
        "method": method,
        "query": query,
    }
    with session_scope() as session:
        raw = WialonRawPayload(
            tenant_id=tenant_id,
            integration_id=integration_id,
            kind="push",
            content_type=content_type,
            sha256=hashlib.sha256(body).hexdigest(),
            size_bytes=len(body),
            payload=capture,
        )
        session.add(raw)
        session.flush()
        return enqueue(
            session,
            InboxEvent,
            tenant_id=tenant_id,
            dedupe_key=digest,
            source="wialon",
            integration_id=integration_id,
            payload={
                **capture,
                "raw_payload_id": str(raw.id),
            },
        )


@router.api_route("/webhooks/wialon/{integration_id}", methods=["GET", "POST"])
async def wialon_webhook(
    request: Request,
    integration_id: uuid.UUID,
    publisher: Annotated[Publisher, Depends(get_publisher)],
    k: str = "",
) -> dict[str, bool]:
    try:
        tenant_id, integration_id, auth_stale = await run_in_threadpool(
            cached_authenticate, integration_id, k
        )
    except SQLAlchemyError:
        raise Problem(503, "database_unavailable") from None
    query = {key: value for key, value in request.query_params.items() if key != "k"}
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_BODY:
            raise Problem(413, "payload_too_large")
        chunks.append(chunk)
    body = b"".join(chunks)
    content_type = request.headers.get("content-type", "")
    try:
        if auth_stale:
            raise SQLAlchemyError("authentication database unavailable")
        inbox_id = await run_in_threadpool(
            persist, tenant_id, integration_id, body, content_type, request.method, query
        )
    except SQLAlchemyError:
        payload = json.dumps(
            {
                "integration_id": str(integration_id),
                "tenant_id": str(tenant_id),
                "body_base64": base64.b64encode(body).decode("ascii"),
                "content_type": content_type,
                "method": request.method,
                "query": query,
            }
        ).encode()
        try:
            await run_in_threadpool(
                publisher.publish, get_settings().PUBSUB_TOPIC_INBOUND_RAW, payload, {}
            )
        except Exception:
            raise Problem(503, "ingress_unavailable") from None
        return {"ok": True}
    with suppress(Exception):
        await run_in_threadpool(
            publisher.publish, get_settings().PUBSUB_TOPIC_INBOUND, str(inbox_id).encode(), {}
        )
    return {"ok": True}


app = create_app("integration-ingress")
app.include_router(wialon_access_router)
app.include_router(router)
app.include_router(meta_router)
