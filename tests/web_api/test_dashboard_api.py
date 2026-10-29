from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid7

import pytest
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.finops import UsageEvent
from lockus.services.platform_api import app
from tests.support.client import login_as, make_client
from tests.support.factories import make_tenant, make_user


@pytest.mark.db
@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["admin", "operator", "viewer"])
async def test_dashboard_is_tenant_scoped(clean_db: str, role: str) -> None:
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant, other = make_tenant(db), make_tenant(db)
        user = make_user(db, tenant, role=role)
        for org, amount in ((tenant, 2), (other, 99)):
            db.add(
                UsageEvent(
                    tenant_id=org.id,
                    occurred_at=datetime.now(UTC),
                    kind="whatsapp_message",
                    feature="alert",
                    quantity=Decimal(amount),
                    cost_status="not_billable",
                    source_type="outbound_message",
                    source_id=uuid7(),
                )
            )
        db.commit()
    async with make_client(app) as client:
        await login_as(client, user)
        response = await client.get("/api/v1/dashboard/summary")
        assert response.status_code == 200, response.text
        assert Decimal(response.json()["messages_consumed_month"]) == 2
        assert "cost" not in response.text
        assert (await client.get("/api/v1/platform/health")).status_code == 403
