"""Idempotent usage records with costs computed from effective rate cards."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.db.models.events import OutboundMessage
from lockus.db.models.finops import UsageEvent
from lockus.finops.rates import find_rate


def record_message_usage(
    session: Session, message: OutboundMessage, phone: str, occurred_at: datetime
) -> None:
    country = "MX" if phone.startswith("+52") else "*"
    category = message.category if message.kind == "template" else "service"
    rate = find_rate(session, "meta_whatsapp", category, country, "default", occurred_at.date())
    priced = rate is not None and rate.price_usd is not None and rate.status == "official"
    session.execute(
        insert(UsageEvent)
        .values(
            tenant_id=message.tenant_id,
            customer_id=message.customer_id,
            occurred_at=occurred_at,
            kind="whatsapp_message",
            feature="test"
            if message.test_run_id
            else ("alert" if message.kind == "template" else "agent_reply"),
            category=category,
            direction="outbound",
            country=country,
            quantity=Decimal(1),
            cost_estimated_usd=rate.price_usd if priced and rate is not None else None,
            cost_status="estimated" if priced else "pending_official_rate",
            rate_card_ids=[rate.id] if rate else [],
            source_type="outbound_message",
            source_id=message.id,
            test_run_id=message.test_run_id,
        )
        .on_conflict_do_nothing(constraint="un_eventos_consumo_origen")
    )


def record_ai_usage(
    session: Session,
    *,
    tenant_id: uuid.UUID,
    customer_id: uuid.UUID | None,
    source_id: uuid.UUID,
    occurred_at: datetime,
    model: str,
    tokens_in: int,
    tokens_cached: int,
    tokens_out: int,
    test_run_id: uuid.UUID | None = None,
) -> None:
    counts = (tokens_in, tokens_cached, tokens_out)
    if any(count < 0 for count in counts):
        raise ValueError("negative_token_count")
    rates = [
        find_rate(session, "openai", model, "*", component, occurred_at.date())
        for component in ("input", "cached_input", "output")
    ]
    priced = all(
        rate is not None and rate.status == "official" and rate.price_usd is not None
        for rate in rates
    )
    cost = None
    if priced:
        cost = sum(
            (
                Decimal(count) * rate.price_usd
                for count, rate in zip(counts, rates, strict=True)
                if rate is not None and rate.price_usd is not None
            ),
            Decimal(0),
        ) / Decimal(1000000)
    session.execute(
        insert(UsageEvent)
        .values(
            tenant_id=tenant_id,
            customer_id=customer_id,
            occurred_at=occurred_at,
            kind="openai_call",
            feature="test" if test_run_id else "agent_ai",
            model=model,
            tokens_in=tokens_in,
            tokens_cached=tokens_cached,
            tokens_out=tokens_out,
            quantity=Decimal(1),
            cost_estimated_usd=cost,
            cost_status="estimated" if priced else "pending_official_rate",
            rate_card_ids=[rate.id for rate in rates if rate is not None],
            source_type="ai_run",
            source_id=source_id,
            test_run_id=test_run_id,
        )
        .on_conflict_do_nothing(constraint="un_eventos_consumo_origen")
    )
