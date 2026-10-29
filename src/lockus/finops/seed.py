"""Seed versioned reference prices from data, without overwriting later edits."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.db.models.finops import RateCard


def seed_rate_cards(session: Session) -> None:
    rows = json.loads(Path(__file__).with_name("rate_cards.json").read_text(encoding="utf-8"))
    for row in rows:
        row["effective_from"] = date.fromisoformat(row["effective_from"])
        row["verified_at"] = date.fromisoformat(row["verified_at"])
        if row["price_usd"] is not None:
            row["price_usd"] = Decimal(row["price_usd"])
        session.execute(
            insert(RateCard).values(**row).on_conflict_do_nothing(constraint="un_tarifas_version")
        )
