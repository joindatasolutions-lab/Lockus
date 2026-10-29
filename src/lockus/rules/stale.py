"""Politica de caducidad de alertas."""

from datetime import datetime, timedelta


def is_stale(occurred_at: datetime, now: datetime, stale_after_seconds: int) -> bool:
    return now - occurred_at > timedelta(seconds=stale_after_seconds)
