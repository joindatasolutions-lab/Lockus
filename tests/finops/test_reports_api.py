import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.customers import Customer
from lockus.db.models.finops import UsageDailyRollup, UsageEvent
from lockus.finops.rollups import rollup_usage
from lockus.services.platform_api import app
from tests.support.client import csrf_headers, login_as, make_client
from tests.support.factories import make_tenant, make_user


@pytest.mark.db
@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["admin", "operator", "viewer"])
async def test_usage_visibility_and_csv(clean_db: str, role: str) -> None:
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
        other = make_tenant(db)
        user = make_user(db, tenant, role=role)
        customer = Customer(tenant_id=tenant.id, name="First")
        stranger = Customer(tenant_id=other.id, name="Other")
        db.add_all([customer, stranger])
        db.flush()
        db.add(
            UsageEvent(
                tenant_id=tenant.id,
                customer_id=customer.id,
                occurred_at=datetime.now(UTC),
                kind="whatsapp_message",
                feature="alert",
                category="utility",
                direction="outbound",
                quantity=Decimal(1),
                cost_estimated_usd=Decimal("1.2"),
                cost_status="estimated",
                source_type="outbound_message",
                source_id=uuid.uuid7(),
            )
        )
        db.commit()
        assert rollup_usage(db) == 1
        assert rollup_usage(db) == 1
        db.commit()
        assert db.scalar(select(func.count()).select_from(UsageDailyRollup)) == 1
        assert db.scalar(select(UsageDailyRollup)).quantity == Decimal(1)
        customer_id, stranger_id = customer.id, stranger.id
    async with make_client(app) as client:
        await login_as(client, user)
        for path in [
            f"/api/v1/usage/customers/{customer_id}",
            "/api/v1/usage/customers",
            f"/api/v1/customers/{customer_id}/summary",
        ]:
            response = await client.get(path)
            assert response.status_code == 200, response.text
            assert "cost" not in response.text
        response = await client.get(f"/api/v1/usage/customers/{customer_id}/export.csv")
        assert response.status_code == 200
        assert response.content.startswith(b"date,kind,category,direction,quantity\n")
        assert response.headers["content-type"] == "text/csv; charset=utf-8"
        assert (await client.get(f"/api/v1/usage/customers/{stranger_id}")).status_code == 404
        assert (
            await client.post("/api/v1/rate-cards", json={}, headers=csrf_headers(client))
        ).status_code == 403
        assert (await client.get("/api/v1/platform/costs")).status_code == 403
        assert (await client.get("/api/v1/settings/kill-switch")).status_code == 403
        invalid = await client.get(
            f"/api/v1/usage/customers/{customer_id}?from=2026-12-31&to=2026-01-01"
        )
        assert invalid.status_code == 422 and invalid.json()["code"] == "validation_error"
        if role != "admin":
            denied = await client.post(
                "/api/v1/budgets",
                headers=csrf_headers(client),
                json={"metric": "messages", "period": "day", "limit_value": "1", "action": "block"},
            )
            assert denied.status_code == 403


def test_csv_headers_and_pending_cost() -> None:
    from lockus.finops.csvout import render

    row = {
        "date": "2026-10-29",
        "kind": "whatsapp_message",
        "category": "utility",
        "direction": "outbound",
        "quantity": "1",
        "cost_estimated_usd": None,
        "cost_status": "pending_official_rate",
    }
    assert (
        render([row], True)
        == "date,kind,category,direction,quantity,cost_estimated_usd,cost_status\n"
        "2026-10-29,whatsapp_message,utility,outbound,1,,pending_official_rate\n"
    )


@pytest.mark.db
@pytest.mark.asyncio
async def test_sweep_endpoint_rebuilds_after_purge(clean_db: str) -> None:
    from sqlalchemy import text

    from lockus.services.app_factory import create_app
    from lockus.services.internal_queue import queue_router

    with Session(get_engine()) as db:
        tenant = make_tenant(db)
        db.add(
            UsageEvent(
                tenant_id=tenant.id,
                occurred_at=datetime.now(UTC),
                kind="openai_call",
                feature="agent_ai",
                quantity=Decimal(1),
                cost_status="pending_official_rate",
                source_type="ai_run",
                source_id=uuid.uuid7(),
            )
        )
        db.commit()
    event_app = create_app("event-worker")
    event_app.include_router(queue_router("event-worker"))
    async with make_client(event_app) as client:
        for _ in range(2):
            response = await client.post(
                "/internal/sweeps/rollup-usage", headers={"X-Internal-Token": "test-internal-token"}
            )
            assert response.status_code == 200 and response.json() == {"rolled_up": 1}
        with Session(get_engine()) as db:
            assert db.scalar(select(func.count()).select_from(UsageDailyRollup)) == 1
            db.execute(text("SET LOCAL lockus.allow_purge = 'on'"))
            db.execute(text("DELETE FROM eventos_consumo"))
            db.commit()
        response = await client.post(
            "/internal/sweeps/rollup-usage", headers={"X-Internal-Token": "test-internal-token"}
        )
        assert response.status_code == 200 and response.json() == {"rolled_up": 0}
    with Session(get_engine()) as db:
        assert db.scalar(select(func.count()).select_from(UsageDailyRollup)) == 0


@pytest.mark.db
def test_report_preserves_not_billable_status(clean_db: str) -> None:
    from lockus.finops.reports import customer_usage

    with Session(get_engine()) as db:
        tenant = make_tenant(db)
        customer = Customer(tenant_id=tenant.id, name="Synthetic")
        db.add(customer)
        db.flush()
        db.add(
            UsageEvent(
                tenant_id=tenant.id,
                customer_id=customer.id,
                occurred_at=datetime.now(UTC),
                kind="openai_call",
                feature="agent_ai",
                quantity=Decimal(1),
                cost_status="not_billable",
                source_type="ai_run",
                source_id=uuid.uuid7(),
            )
        )
        db.flush()
        today = datetime.now(UTC).date()
        rows = customer_usage(db, tenant.id, customer.id, today, today, True)
        assert rows[0]["cost_status"] == "not_billable"
