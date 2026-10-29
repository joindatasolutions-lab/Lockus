"""Usage endpoints scoped to the authenticated organization."""

from datetime import UTC, date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from lockus.api.deps import Database, TenantScope
from lockus.domain.clients import customers
from lockus.finops import csvout, reports
from lockus.finops.response_schemas import CustomerSummaryView, CustomerUsageView, UsagePage
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1", tags=["usage"])
Reader = Annotated[Principal, Depends(require_role("admin", "operator", "viewer", "super_admin"))]


def dates(start: date | None, end: date | None) -> tuple[date, date]:
    today = datetime.now(UTC).date()
    a, b = start or today.replace(day=1), end or today
    reports.bounds(a, b)
    return a, b


@router.get("/usage/customers", response_model=UsagePage, response_model_exclude_unset=True)
def list_usage(
    actor: Reader,
    db: Database,
    context: TenantScope,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> object:
    a, b = dates(start, end)
    rows, next_cursor = customers.list_customers(db, context, cursor, limit, None, None)
    return {
        "items": [
            {
                "customer_id": row.id,
                "name": row.name,
                "usage": reports.customer_usage(
                    db, context.tenant_id, row.id, a, b, actor.user.role == "super_admin"
                ),
            }
            for row in rows
        ],
        "next_cursor": next_cursor,
    }


@router.get(
    "/usage/customers/{customer_id}",
    response_model=CustomerUsageView,
    response_model_exclude_unset=True,
)
def customer_usage(
    customer_id: UUID,
    actor: Reader,
    db: Database,
    context: TenantScope,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
) -> object:
    customers.get(db, context, customer_id)
    a, b = dates(start, end)
    return {
        "customer_id": customer_id,
        "items": reports.customer_usage(
            db, context.tenant_id, customer_id, a, b, actor.user.role == "super_admin"
        ),
    }


@router.get("/usage/customers/{customer_id}/export.csv")
def export_usage(
    customer_id: UUID,
    actor: Reader,
    db: Database,
    context: TenantScope,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
) -> Response:
    data = customer_usage(customer_id, actor, db, context, start, end)
    assert isinstance(data, dict)
    rows = data["items"]
    assert isinstance(rows, list)
    return Response(
        csvout.render(rows, actor.user.role == "super_admin"), media_type="text/csv; charset=utf-8"
    )


@router.get(
    "/customers/{customer_id}/summary",
    response_model=CustomerSummaryView,
    response_model_exclude_unset=True,
)
def customer_summary(
    customer_id: UUID, actor: Reader, db: Database, context: TenantScope
) -> object:
    today = datetime.now(UTC).date()
    return {
        **customers.summary_counts(db, context, customer_id),
        "usage": reports.customer_usage(
            db,
            context.tenant_id,
            customer_id,
            today.replace(day=1),
            today,
            actor.user.role == "super_admin",
        ),
    }
