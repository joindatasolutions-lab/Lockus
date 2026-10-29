"""Full jitter con generador inyectable."""

import random

from lockus.core.config import Settings, get_settings


def next_delay(
    attempt: int, *, rng: random.Random | None = None, settings: Settings | None = None
) -> float:
    config = settings or get_settings()
    base, cap = config.OUTBOX_BACKOFF_BASE_SECONDS, config.OUTBOX_BACKOFF_CAP_SECONDS
    if attempt < 0 or base < 0 or cap < 0:
        raise ValueError("Invalid backoff")
    if base == 0 or cap == 0:
        return 0.0
    # Evita exponentes sin limite para intentos corruptos o configuraciones extremas.
    ceiling = cap if attempt >= cap.bit_length() else min(cap, base * 2**attempt)
    return (rng or random.Random()).uniform(0, ceiling)
