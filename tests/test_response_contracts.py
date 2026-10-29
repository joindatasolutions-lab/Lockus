"""Response contracts preserve JSON shapes and role-dependent omissions."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

from fastapi.encoders import jsonable_encoder
from pydantic import TypeAdapter

from lockus.domain.accounts.response_schemas import BreakGlassView
from lockus.finops.response_schemas import CustomerSummaryView
from lockus.messaging.response_schemas import MessageView


def test_break_glass_datetime_matches_existing_json_encoding() -> None:
    now = datetime.now(UTC)
    row = {
        "id": uuid4(),
        "tenant_id": uuid4(),
        "granted_to_user_id": uuid4(),
        "reason": "support reason",
        "created_at": now,
        "expires_at": now,
        "revoked_at": None,
    }
    encoded = TypeAdapter(BreakGlassView).dump_python(
        BreakGlassView.model_validate(row), mode="json", exclude_unset=True
    )
    assert encoded == jsonable_encoder(row)


def test_usage_cost_fields_follow_returned_role_shape() -> None:
    item = {
        "date": date.today(),
        "kind": "openai_call",
        "category": "",
        "direction": "",
        "quantity": Decimal("1.000"),
    }
    base = {"contacts": 0, "units": 0, "usage": [item]}
    tenant = CustomerSummaryView.model_validate(base).model_dump(mode="json", exclude_unset=True)
    assert tenant == jsonable_encoder(base)
    cost_item = {**item, "cost_estimated_usd": Decimal("0.125000"), "cost_status": "estimated"}
    privileged = {**base, "usage": [cost_item]}
    assert CustomerSummaryView.model_validate(privileged).model_dump(
        mode="json", exclude_unset=True
    ) == jsonable_encoder(privileged)


def test_viewer_message_keeps_body_absent() -> None:
    now = datetime.now(UTC)
    row = {
        "id": uuid4(),
        "customer_id": None,
        "contact_id": uuid4(),
        "kind": "text",
        "category": "service",
        "status": "sent",
        "failure_code": None,
        "wamid": None,
        "created_at": now,
        "sent_at": now,
        "delivered_at": None,
        "read_at": None,
        "phone_e164": "+52xxxxxxx5678",
    }
    assert MessageView.model_validate(row).model_dump(
        mode="json", exclude_unset=True
    ) == jsonable_encoder(row)
