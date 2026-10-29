"""Publicador local sin red, con copias de los atributos publicados."""

from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class PublishedMessage:
    topic: str
    data: bytes
    attributes: dict[str, str]


class FakePublisher:
    def __init__(self) -> None:
        self.messages: list[PublishedMessage] = []
        self._lock = Lock()

    def publish(self, topic: str, data: bytes, attributes: dict[str, str]) -> str:
        with self._lock:
            self.messages.append(PublishedMessage(topic, data, dict(attributes)))
            return str(len(self.messages))
