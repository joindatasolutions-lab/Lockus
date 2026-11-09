"""Authenticated Meta webhook ingestion."""

import hmac
import json
import uuid
from contextlib import suppress
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool
from starlette.responses import PlainTextResponse

from lockus.core.config import get_settings
from lockus.core.problems import Problem
from lockus.db.models.core import Tenant
from lockus.db.models.queue import InboxEvent
from lockus.db.session import session_scope
from lockus.messaging.signature import verify_signature
from lockus.queue.inbox import enqueue
from lockus.queue.pubsub import Publisher, get_publisher
from lockus.security.meta_payload import seal_meta_item

router = APIRouter()
MAX_BODY = 1024 * 1024


@router.get("/webhooks/meta", response_class=PlainTextResponse)
def verify_webhook(
    mode: Annotated[str, Query(alias="hub.mode")] = "",
    token: Annotated[str, Query(alias="hub.verify_token")] = "",
    challenge: Annotated[str, Query(alias="hub.challenge")] = "",
) -> str:
    expected = get_settings().META_WEBHOOK_VERIFY_TOKEN
    if (
        not expected
        or mode != "subscribe"
        or not hmac.compare_digest(token.encode(), expected.encode())
    ):
        raise Problem(403, "forbidden")
    return challenge


def persist_meta(data: object) -> list[uuid.UUID]:
    if not isinstance(data, dict) or not isinstance(data.get("entry"), list):
        raise Problem(400, "invalid_webhook")
    ids: list[uuid.UUID] = []
    with session_scope() as session:
        for entry in data["entry"]:
            if not isinstance(entry, dict) or not isinstance(entry.get("changes"), list):
                continue
            for change in entry["changes"]:
                value = change.get("value") if isinstance(change, dict) else None
                if not isinstance(value, dict):
                    continue
                metadata = value.get("metadata")
                phone_id = metadata.get("phone_number_id") if isinstance(metadata, dict) else None
                if not isinstance(phone_id, str) or not phone_id:
                    continue
                tenant_id = session.scalar(
                    select(Tenant.id).where(Tenant.meta_phone_number_id == phone_id)
                )
                if tenant_id is None:
                    continue
                for kind in ("messages", "statuses"):
                    items = value.get(kind)
                    if not isinstance(items, list):
                        continue
                    for item in items:
                        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                            continue
                        identifier = item["id"]
                        state = item.get("status") if kind == "statuses" else None
                        if kind == "statuses" and not isinstance(state, str):
                            continue
                        key = (
                            f"meta:{kind}:{identifier}:{state}"
                            if state
                            else f"meta:{kind}:{identifier}"
                        )
                        ids.append(
                            enqueue(
                                session,
                                InboxEvent,
                                tenant_id=tenant_id,
                                dedupe_key=key,
                                source="meta",
                                payload={"kind": kind, **seal_meta_item(item)},
                            )
                        )
    return ids


@router.post("/webhooks/meta")
async def meta_webhook(
    request: Request, publisher: Annotated[Publisher, Depends(get_publisher)]
) -> dict[str, bool]:
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_BODY:
            raise Problem(413, "payload_too_large")
        chunks.append(chunk)
    body = b"".join(chunks)
    if not verify_signature(
        body, request.headers.get("x-hub-signature-256", ""), get_settings().META_APP_SECRET
    ):
        raise Problem(401, "unauthorized")
    try:
        data = json.loads(body)
    except ValueError, UnicodeDecodeError:
        raise Problem(400, "invalid_webhook") from None
    ids = await run_in_threadpool(persist_meta, data)
    for event_id in ids:
        with suppress(Exception):
            await run_in_threadpool(
                publisher.publish, get_settings().PUBSUB_TOPIC_INBOUND, str(event_id).encode(), {}
            )
    return {"ok": True}
