"""Super-admin versioned rates and validated CSV upload."""

import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from lockus.api.deps import Database
from lockus.core.problems import Problem
from lockus.db.models.finops import RateCard
from lockus.domain.response_types import Page
from lockus.finops.rate_admin import add_rate, all_rates
from lockus.finops.response_schemas import RateImportView, RateView
from lockus.security.rbac import require_role
from lockus.security.sessions import Principal

router = APIRouter(prefix="/api/v1/rate-cards", tags=["rate-cards"])
Admin = Annotated[Principal, Depends(require_role("super_admin"))]


class RateInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["openai", "gcp"]
    key: str = Field(min_length=1, max_length=200)
    country: str = Field(min_length=1, max_length=3)
    unit: Literal["message", "1m_tokens"]
    component: Literal["default", "input", "cached_input", "output"]
    price_usd: Decimal = Field(ge=0, max_digits=14, decimal_places=6)
    effective_from: date
    source_url: HttpUrl
    verified_at: date


def view(row: RateCard) -> dict[str, object]:
    return {
        "id": row.id,
        "provider": row.provider,
        "key": row.key,
        "country": row.country,
        "unit": row.unit,
        "component": row.component,
        "price_usd": row.price_usd,
        "status": row.status,
        "effective_from": row.effective_from,
        "effective_to": row.effective_to,
        "source_url": row.source_url,
        "verified_at": row.verified_at,
    }


@router.get("", response_model=Page[RateView], response_model_exclude_unset=True)
def list_rates(
    actor: Admin,
    db: Database,
    cursor: str | None = Query(None, max_length=200),
    limit: int = Query(50, ge=1, le=200),
) -> object:
    rows, next_cursor = all_rates(db, cursor, limit)
    return {"items": [view(row) for row in rows], "next_cursor": next_cursor}


@router.post("", status_code=201, response_model=RateView, response_model_exclude_unset=True)
def create_rate(data: RateInput, actor: Admin, db: Database) -> object:
    values = data.model_dump()
    values["source_url"] = str(data.source_url)
    return view(add_rate(db, values, actor.user.id))


@router.post(
    "/import.csv", status_code=201, response_model=RateImportView, response_model_exclude_unset=True
)
def import_csv(
    actor: Admin,
    db: Database,
    content: Annotated[str, Body(media_type="text/csv", max_length=100000)],
) -> object:
    try:
        reader = csv.DictReader(StringIO(content, newline=""), strict=True)
        if reader.fieldnames != [
            "category",
            "price_usd",
            "effective_from",
            "source_url",
            "verified_at",
        ]:
            raise ValueError
        parsed: list[dict[str, object]] = []
        for row in reader:
            if None in row or row["category"] not in (
                "marketing",
                "utility",
                "authentication",
                "service",
            ):
                raise ValueError
            price = Decimal(row["price_usd"])
            exponent = price.as_tuple().exponent
            if (
                not price.is_finite()
                or price < 0
                or not isinstance(exponent, int)
                or exponent < -6
                or price >= Decimal("100000000")
            ):
                raise ValueError
            url = HttpUrl(row["source_url"])
            source = str(url)
            if url.scheme != "https" or url.host not in {
                "developers.facebook.com",
                "www.facebook.com",
                "www.meta.com",
            }:
                raise ValueError
            parsed.append(
                {
                    "provider": "meta_whatsapp",
                    "key": row["category"],
                    "country": "MX",
                    "unit": "message",
                    "component": "default",
                    "price_usd": price,
                    "effective_from": date.fromisoformat(row["effective_from"]),
                    "source_url": source,
                    "verified_at": date.fromisoformat(row["verified_at"]),
                }
            )
        if not parsed or len(parsed) > 100:
            raise ValueError
    except ValueError, InvalidOperation, csv.Error, TypeError:
        raise Problem(422, "invalid_rate_csv") from None
    rows = [view(add_rate(db, values, actor.user.id)) for values in parsed]
    return {"items": rows}
