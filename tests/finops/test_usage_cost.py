import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from lockus.db.engine import get_engine
from lockus.db.models.finops import RateCard, UsageEvent
from lockus.finops.seed import seed_rate_cards
from lockus.finops.usage import record_ai_usage
from tests.support.factories import make_tenant


@pytest.mark.db
def test_seed_ai_cost_idempotency_and_immutable_ledger(clean_db: str) -> None:
    with Session(get_engine(), expire_on_commit=False) as session:
        tenant = make_tenant(session)
        seed_rate_cards(session)
        seed_rate_cards(session)
        assert session.scalar(select(func.count()).select_from(RateCard)) == 16
        source = uuid.uuid7()
        params = dict(
            tenant_id=tenant.id,
            customer_id=None,
            source_id=source,
            occurred_at=datetime.now(UTC),
            model="gpt-6.1-terra",
            tokens_in=1000000,
            tokens_cached=1000000,
            tokens_out=500000,
        )
        record_ai_usage(session, **params)
        record_ai_usage(session, **params)
        session.commit()
        event = session.scalar(select(UsageEvent))
        assert event is not None and event.cost_estimated_usd == Decimal("3.55")
        assert event.cost_status == "estimated" and len(event.rate_card_ids) == 3
        assert session.scalar(select(func.count()).select_from(UsageEvent)) == 1
        with pytest.raises(DBAPIError) as exc:
            session.execute(text("DELETE FROM eventos_consumo"))
        assert getattr(exc.value.orig, "sqlstate", None) == "23001"
        session.rollback()
