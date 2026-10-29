import base64
import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.capture import WialonRawPayload
from lockus.db.models.core import BreakGlassGrant
from lockus.db.models.queue import InboxEvent
from lockus.db.models.wialon import WialonIntegration
from lockus.services.platform_api import app
from tests.support.client import csrf_headers, login_as, make_client
from tests.support.factories import make_tenant, make_user


@pytest.mark.db
@pytest.mark.asyncio
async def test_replay_requires_permission_and_tenant_grant(clean_db: str) -> None:
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant, other = make_tenant(db), make_tenant(db)
        admin = make_user(db, tenant, role="admin")
        superuser = make_user(db, role="super_admin")
        integration = WialonIntegration(
            tenant_id=tenant.id,
            name="Synthetic",
            base_url="https://example.invalid",
            secret_ref="TEST_TOKEN",
            webhook_secret_ref="TEST_WEBHOOK",
        )
        db.add(integration)
        db.flush()
        payload = base64.b64encode(
            json.dumps(
                {
                    "unit_id": "42",
                    "event_type": "alarm",
                    "occurred_at": datetime.now(UTC).isoformat(),
                }
            ).encode()
        ).decode()
        rows = [
            WialonRawPayload(
                tenant_id=tenant.id,
                integration_id=integration.id,
                kind="push",
                content_type="application/json",
                sha256=str(i) * 64,
                size_bytes=10,
                payload={"body_base64": payload},
            )
            for i in range(2)
        ]
        db.add_all(rows)
        db.add(
            BreakGlassGrant(
                tenant_id=tenant.id,
                granted_to_user_id=superuser.id,
                reason="Prueba sintetica",
                expires_at=datetime.now(UTC) + timedelta(minutes=30),
            )
        )
        db.commit()
        data = {"integration_id": str(integration.id), "payload_ids": [str(row.id) for row in rows]}
        tenant_id, other_id = str(tenant.id), str(other.id)
    async with make_client(app) as client:
        await login_as(client, admin)
        denied = await client.post(
            "/api/v1/test-console/replay", json=data, headers=csrf_headers(client)
        )
        assert denied.status_code == 403 and denied.json()["code"] == "forbidden"
        assert (
            await client.get("/api/v1/test-console/runs/00000000-0000-0000-0000-000000000001")
        ).status_code == 403
    async with make_client(app) as client:
        await login_as(client, superuser)
        headers = {**csrf_headers(client), "X-Tenant-Id": tenant_id}
        health = await client.get("/api/v1/platform/health")
        assert health.status_code == 200 and "queues" in health.json()
        denied = await client.post(
            "/api/v1/test-console/simulate-inbound",
            json={"phone": "+5215500000001", "body": "mensaje sintetico"},
            headers=headers,
        )
        assert denied.status_code == 403 and denied.json()["code"] == "forbidden"
        response = await client.post("/api/v1/test-console/replay", json=data, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["inbox_created"] == 2
        run_id = response.json()["test_run_id"]
        result = await client.get(f"/api/v1/test-console/runs/{run_id}", headers=headers)
        assert result.status_code == 200 and result.json()["outbound_by_status"] == {}
        assert (
            await client.get(
                f"/api/v1/test-console/runs/{run_id}", headers={"X-Tenant-Id": other_id}
            )
        ).status_code == 403
    with Session(get_engine()) as db:
        rows = db.scalars(select(InboxEvent).where(InboxEvent.test_run_id == run_id)).all()
        assert len(rows) == 2 and all(row.source == "replay" for row in rows)
