"""Estimaciones ilustrativas calculadas desde datos versionados."""

import json
from decimal import Decimal
from pathlib import Path
from typing import cast


def estimate(scenario: str) -> dict[str, object]:
    data = json.loads(Path(__file__).with_name("scenarios.json").read_text(encoding="utf-8"))
    rates = json.loads(
        (Path(__file__).parent.parent / "finops" / "rate_cards.json").read_text(encoding="utf-8")
    )
    selected = data["scenarios"][scenario]
    prices = {
        row["component"]: Decimal(row["price_usd"])
        for row in rates
        if row["provider"] == "openai" and row["key"] == data["model"]
    }
    cost = sum(Decimal(data["tokens"][key]) * price for key, price in prices.items())
    cost *= Decimal(selected["queries"]) / Decimal(1_000_000)
    return {
        "scenario": scenario,
        "model": data["model"],
        "messages": selected["messages"],
        "queries": selected["queries"],
        "tokens_per_query": cast(dict[str, int], data["tokens"]),
        "ai_usd": str(cost.quantize(Decimal("0.01"))),
        "whatsapp": {
            "total": selected["messages"],
            "categories": "pendiente de distribucion",
            "cost_status": "pending_official_rate",
        },
    }
