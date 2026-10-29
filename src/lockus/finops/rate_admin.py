"""Versioned rate administration."""

from datetime import date
from uuid import UUID

from sqlalchemy import select, tuple_
from sqlalchemy.orm import Session

from lockus.core.problems import Problem
from lockus.db.models.finops import RateCard
from lockus.domain.accounts.pagination import decode_cursor, encode_cursor


def all_rates(db: Session, cursor: str | None, limit: int) -> tuple[list[RateCard], str | None]:
    query = select(RateCard)
    if cursor:
        query = query.where(tuple_(RateCard.created_at, RateCard.id) < decode_cursor(cursor))
    rows = list(
        db.scalars(query.order_by(RateCard.created_at.desc(), RateCard.id.desc()).limit(limit + 1))
    )
    more = len(rows) > limit
    rows = rows[:limit]
    return rows, encode_cursor(rows[-1].created_at, rows[-1].id) if more else None


def add_rate(db: Session, values: dict[str, object], actor_id: UUID) -> RateCard:
    day = values["effective_from"]
    assert isinstance(day, date)
    query = (
        select(RateCard)
        .where(
            RateCard.provider == values["provider"],
            RateCard.key == values["key"],
            RateCard.country == values["country"],
            RateCard.component == values["component"],
        )
        .order_by(RateCard.effective_from.desc())
        .with_for_update()
    )
    existing = list(db.scalars(query))
    if any(row.effective_from >= day for row in existing):
        raise Problem(409, "rate_version_conflict")
    for row in existing:
        if row.effective_to is None or row.effective_to > day:
            row.effective_to = day
    row = RateCard(**values, created_by=actor_id, status="official")
    db.add(row)
    db.flush()
    return row
