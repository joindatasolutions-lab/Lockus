"""Provider contract and safe error codes."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SendResult:
    wamid: str


class ProviderError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class TransientError(ProviderError):
    pass


class PermanentError(ProviderError):
    pass


class WindowClosed(PermanentError):
    pass


class WhatsAppProvider(Protocol):
    def send_template(
        self, to: str, template_name: str, language: str, params: list[str]
    ) -> SendResult: ...

    def send_text(self, to: str, body: str) -> SendResult: ...
