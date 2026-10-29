"""Pub/Sub solo despierta workers; PostgreSQL conserva los eventos."""

from functools import lru_cache
from typing import Protocol

from lockus.core.config import get_settings


class Publisher(Protocol):
    def publish(self, topic: str, data: bytes, attributes: dict[str, str]) -> str: ...


@lru_cache(maxsize=1)
def get_publisher() -> Publisher:
    settings = get_settings()
    if settings.PUBSUB_MODE == "gcp":
        from lockus.queue.pubsub.gcp import GcpPublisher

        return GcpPublisher(settings.GCP_PROJECT_ID)
    from lockus.queue.pubsub.fake import FakePublisher

    return FakePublisher()
