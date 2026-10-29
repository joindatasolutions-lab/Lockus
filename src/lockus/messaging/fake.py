"""In-memory provider for tests and local development."""

import uuid

from lockus.messaging.provider import SendResult


class FakeWhatsAppProvider:
    def __init__(self) -> None:
        self.sent: list[dict[str, object]] = []

    def send_template(
        self, to: str, template_name: str, language: str, params: list[str]
    ) -> SendResult:
        self.sent.append(
            {"to": to, "template_name": template_name, "language": language, "params": params}
        )
        return SendResult(f"wamid.FAKE.{uuid.uuid4()}")

    def send_text(self, to: str, body: str) -> SendResult:
        self.sent.append({"to": to, "body": body})
        return SendResult(f"wamid.FAKE.{uuid.uuid4()}")
