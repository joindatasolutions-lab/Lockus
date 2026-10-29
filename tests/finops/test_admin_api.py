from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.core import AuditLog
from lockus.db.models.finops import Budget, RateCard
from lockus.finops.seed import seed_rate_cards
from lockus.services.platform_api import app
from tests.support.client import csrf_headers, login_as, make_client
from tests.support.factories import make_tenant, make_user


@pytest.mark.db
@pytest.mark.asyncio
async def test_admin_budgets_are_tenant_scoped(clean_db: str) -> None:
    with Session(get_engine(), expire_on_commit=False) as db:
        tenant = make_tenant(db)
        user = make_user(db, tenant, role="admin")
        other = make_tenant(db)
        foreign = Budget(
            tenant_id=other.id,
            scope_type="tenant",
            metric="messages",
            period="day",
            limit_value=3,
            action="block",
        )
        db.add(foreign)
        db.commit()
        foreign_id = foreign.id
    async with make_client(app) as client:
        await login_as(client, user)
        headers = csrf_headers(client)
        payload = {"metric": "messages", "period": "day", "limit_value": "3", "action": "block"}
        response = await client.post("/api/v1/budgets", json=payload, headers=headers)
        assert response.status_code == 201, response.text
        budget_id = response.json()["id"]
        assert (await client.get("/api/v1/budgets")).json()["items"][0]["id"] == budget_id
        assert (
            await client.patch(
                f"/api/v1/budgets/{budget_id}", json={"limit_value": "4"}, headers=headers
            )
        ).status_code == 200
        assert (
            await client.post(
                "/api/v1/budgets", json={**payload, "metric": "ai_cost_usd"}, headers=headers
            )
        ).status_code == 403
        assert (
            await client.delete(f"/api/v1/budgets/{budget_id}", headers=headers)
        ).status_code == 204
        assert (
            await client.patch(
                f"/api/v1/budgets/{foreign_id}", json={"limit_value": "4"}, headers=headers
            )
        ).status_code == 404


@pytest.mark.db
@pytest.mark.asyncio
async def test_super_admin_switch_and_rate_csv(clean_db: str) -> None:
    with Session(get_engine(), expire_on_commit=False) as db:
        user = make_user(db, role="super_admin")
        seed_rate_cards(db)
        db.commit()
    async with make_client(app) as client:
        await login_as(client, user)
        headers = csrf_headers(client)
        response = await client.put(
            "/api/v1/settings/kill-switch",
            json={"enabled": True, "reason": "Synthetic reason"},
            headers=headers,
        )
        assert response.status_code == 200 and response.json()["enabled"] is True
        assert (await client.get("/api/v1/settings/kill-switch")).json()["enabled"] is True
        assert (
            await client.put(
                "/api/v1/settings/kill-switch",
                json={"enabled": False, "reason": "Synthetic reason"},
                headers=headers,
            )
        ).status_code == 200
        effective = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()
        data = (
            "category,price_usd,effective_from,source_url,verified_at\nutility,0.123456,"
            + effective
            + ",https://developers.facebook.com/docs/whatsapp/pricing/,2026-10-27\n"
        )
        response = await client.post(
            "/api/v1/rate-cards/import.csv",
            content=data,
            headers={**headers, "content-type": "text/csv"},
        )
        assert response.status_code == 201, response.text
        assert response.json()["items"][0]["status"] == "official"
        page = await client.get("/api/v1/rate-cards?limit=1")
        assert page.status_code == 200 and page.json()["next_cursor"]
        payload_rate = {
            "provider": "openai",
            "key": "gpt-6.1-terra",
            "country": "*",
            "unit": "1m_tokens",
            "component": "input",
            "price_usd": "1.25",
            "effective_from": effective,
            "source_url": "https://developers.openai.com/api/docs/pricing",
            "verified_at": "2026-10-27",
        }
        created_rate = await client.post("/api/v1/rate-cards", json=payload_rate, headers=headers)
        assert created_rate.status_code == 201, created_rate.text
        payload = {
            "metric": "ai_cost_usd",
            "period": "month",
            "limit_value": "20",
            "action": "block",
        }
        created = await client.post("/api/v1/platform/budgets", json=payload, headers=headers)
        assert created.status_code == 201, created.text
        identifier = created.json()["id"]
        assert (await client.get("/api/v1/platform/budgets")).json()["items"][0]["id"] == identifier
        assert (
            await client.patch(
                f"/api/v1/platform/budgets/{identifier}",
                json={"limit_value": "25"},
                headers=headers,
            )
        ).status_code == 200
        assert (
            await client.delete(f"/api/v1/platform/budgets/{identifier}", headers=headers)
        ).status_code == 204
        bad = await client.post(
            "/api/v1/rate-cards/import.csv",
            content="bad,headers\n",
            headers={**headers, "content-type": "text/csv"},
        )
        assert bad.status_code == 422 and bad.json()["code"] == "invalid_rate_csv"
        infra = await client.post(
            "/api/v1/platform/infra-costs",
            json={
                "period_month": "2026-10-01",
                "service": "cloud_run",
                "amount_usd": "4.20",
                "source": "manual",
            },
            headers=headers,
        )
        assert infra.status_code == 201, infra.text
        assert (await client.get("/api/v1/platform/costs")).status_code == 200
    with Session(get_engine()) as db:
        assert (
            db.scalar(select(AuditLog).where(AuditLog.action == "kill_switch.changed")) is not None
        )
        cards = list(
            db.scalars(
                select(RateCard)
                .where(RateCard.provider == "meta_whatsapp", RateCard.key == "utility")
                .order_by(RateCard.effective_from)
            )
        )
        assert len(cards) == 2 and cards[0].effective_to == cards[1].effective_from
        openai = list(
            db.scalars(
                select(RateCard)
                .where(
                    RateCard.provider == "openai",
                    RateCard.key == "gpt-6.1-terra",
                    RateCard.component == "input",
                )
                .order_by(RateCard.effective_from)
            )
        )
        assert len(openai) == 2 and openai[0].effective_to == openai[1].effective_from
