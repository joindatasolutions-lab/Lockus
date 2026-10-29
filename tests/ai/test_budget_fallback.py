from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import select

from lockus.ai.client import AIResponse, FakeAIClient, ToolCall
from lockus.ai.gateway import answer_inbound
from lockus.ai.handoff import HANDOFF_TEXT
from lockus.core.config import get_settings
from lockus.db.models.ai import AIRun
from lockus.db.models.finops import Budget, RateCard, UsageEvent


def test_budget_blocks_before_call(world):
    db, tenant, customer, contact, unit, conversation, inbound = world
    db.add(
        Budget(
            tenant_id=tenant.id,
            customer_id=customer.id,
            scope_type="customer",
            metric="ai_cost_usd",
            period="day",
            limit_value=Decimal("1"),
            action="block",
            is_active=True,
        )
    )
    db.add(
        UsageEvent(
            tenant_id=tenant.id,
            customer_id=customer.id,
            occurred_at=datetime.now(UTC),
            kind="openai_call",
            feature="agent_ai",
            quantity=1,
            cost_estimated_usd=Decimal("1"),
            cost_status="estimated",
            source_type="ai_run",
            source_id=unit.id,
        )
    )
    db.commit()
    fake = FakeAIClient([AIResponse(text="should not run")])
    assert answer_inbound(db, inbound, client=fake) == HANDOFF_TEXT
    assert not fake.inputs
    db.expire_all()
    assert db.scalar(select(AIRun)).status == "blocked_by_budget"


def test_cap_accounts_for_prior_call_in_same_run(world):
    db, tenant, customer, contact, unit, conversation, inbound = world
    db.add(
        Budget(
            tenant_id=tenant.id,
            customer_id=customer.id,
            scope_type="customer",
            metric="ai_cost_usd",
            period="day",
            limit_value=Decimal("1"),
            action="block",
            is_active=True,
        )
    )
    db.add(
        RateCard(
            provider="openai",
            key=get_settings().OPENAI_MODEL,
            country="*",
            unit="1m_tokens",
            component="input",
            price_usd=Decimal("1"),
            status="official",
            effective_from=datetime.now(UTC).date(),
            source_url="https://example.invalid",
            verified_at=datetime.now(UTC).date(),
        )
    )
    db.commit()
    fake = FakeAIClient(
        [
            AIResponse(calls=[ToolCall("c", "list_my_units", {})], tokens_in=1000000),
            AIResponse(text="should not run"),
        ]
    )
    assert answer_inbound(db, inbound, client=fake) == HANDOFF_TEXT
    assert len(fake.inputs) == 1
    db.expire_all()
    run = db.scalar(select(AIRun))
    assert run.status == "blocked_by_budget" and run.tokens_in == 1000000


def test_daily_runs_cap_blocks_even_without_rates(world, monkeypatch):
    db, tenant, customer, contact, unit, conversation, inbound = world
    monkeypatch.setenv("AI_DAILY_RUNS_CAP_DEFAULT", "1")
    get_settings.cache_clear()
    try:
        db.add(
            UsageEvent(
                tenant_id=tenant.id,
                customer_id=customer.id,
                occurred_at=datetime.now(UTC),
                kind="openai_call",
                feature="agent_ai",
                quantity=1,
                cost_estimated_usd=None,
                cost_status="pending_official_rate",
                source_type="ai_run",
                source_id=unit.id,
            )
        )
        db.commit()
        fake = FakeAIClient([AIResponse(text="should not run")])
        assert answer_inbound(db, inbound, client=fake) == HANDOFF_TEXT
        assert not fake.inputs
        db.expire_all()
        assert db.scalar(select(AIRun)).status == "blocked_by_budget"
    finally:
        get_settings.cache_clear()
