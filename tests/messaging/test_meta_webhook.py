import hashlib
import hmac
import json
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.customers import Contact
from lockus.db.models.messaging import Conversation, InboundMessage
from lockus.db.models.queue import InboxEvent
from lockus.queue.inbox import drain_batch
from lockus.queue.pubsub import get_publisher
from lockus.services.event_worker import app as event_app  # noqa: F401
from lockus.services.ingress import app
from tests.support.client import make_client
from tests.support.factories import make_tenant


@pytest.mark.db
@pytest.mark.asyncio
async def test_webhook_verification_and_raw_signature(clean_db: str) -> None:
    with Session(get_engine()) as db:
        tenant = make_tenant(db)
        tenant.meta_phone_number_id = "synthetic-id"
        db.commit()
    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "metadata": {"phone_number_id": "synthetic-id"},
                            "messages": [{"id": "wamid.synthetic"}],
                        }
                    }
                ]
            }
        ]
    }
    body = json.dumps(payload, indent=2).encode()
    signature = "sha256=" + hmac.new(b"test-app-secret", body, hashlib.sha256).hexdigest()
    async with make_client(app) as client:
        response = await client.get(
            "/webhooks/meta",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "test-verify-token",
                "hub.challenge": "abc",
            },
        )
        assert response.status_code == 200 and response.text == "abc"
        assert (
            await client.get(
                "/webhooks/meta", params={"hub.mode": "subscribe", "hub.verify_token": "wrong"}
            )
        ).status_code == 403
        assert (await client.post("/webhooks/meta", content=body)).status_code == 401
        assert (
            await client.post(
                "/webhooks/meta", content=body, headers={"X-Hub-Signature-256": signature}
            )
        ).status_code == 200
        assert (
            await client.post(
                "/webhooks/meta", content=body, headers={"X-Hub-Signature-256": signature}
            )
        ).status_code == 200
    with Session(get_engine()) as db:
        assert db.scalar(select(func.count()).select_from(InboxEvent)) == 1


@pytest.mark.db
@pytest.mark.asyncio
async def test_inbound_opens_conversation(clean_db: str) -> None:
    now = datetime.now(UTC)
    with Session(get_engine()) as db:
        tenant = make_tenant(db)
        tenant.meta_phone_number_id = "synthetic-id"
        db.add(Contact(tenant_id=tenant.id, full_name="Synthetic", phone_e164="+525555555555"))
        db.commit()
    item = {
        "id": "wamid.synthetic",
        "from": "525555555555",
        "type": "text",
        "timestamp": str(int(now.timestamp())),
        "text": {"body": "Synthetic"},
    }
    body = json.dumps(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "metadata": {"phone_number_id": "synthetic-id"},
                                "messages": [item],
                            }
                        }
                    ]
                }
            ]
        }
    ).encode()
    signature = "sha256=" + hmac.new(b"test-app-secret", body, hashlib.sha256).hexdigest()
    async with make_client(app) as client:
        assert (
            await client.post(
                "/webhooks/meta", content=body, headers={"X-Hub-Signature-256": signature}
            )
        ).status_code == 200
    assert drain_batch(InboxEvent, get_publisher()) == 1
    with Session(get_engine()) as db:
        conversation = db.scalar(select(Conversation))
        message = db.scalar(select(InboundMessage))
        assert conversation is not None and conversation.window_expires_at is not None
        assert (conversation.window_expires_at - now).total_seconds() > 86398
        assert message is not None and message.body == "Synthetic"
