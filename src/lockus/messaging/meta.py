"""Meta Cloud API adapter; transport is injectable and secrets are never logged."""

import httpx2

from lockus.messaging.provider import PermanentError, SendResult, TransientError, WindowClosed


class MetaCloudProvider:
    def __init__(
        self,
        graph_version: str,
        phone_number_id: str,
        access_token: str,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self._url = f"https://graph.facebook.com/{graph_version}/{phone_number_id}/messages"
        self._token = access_token
        self._client = httpx2.Client(transport=transport, trust_env=False, timeout=10)

    def send_template(
        self, to: str, template_name: str, language: str, params: list[str]
    ) -> SendResult:
        template: dict[str, object] = {"name": template_name, "language": {"code": language}}
        if params:
            template["components"] = [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": value} for value in params],
                }
            ]
        return self._send(
            {"messaging_product": "whatsapp", "to": to, "type": "template", "template": template}
        )

    def send_text(self, to: str, body: str) -> SendResult:
        return self._send(
            {"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body}}
        )

    def _send(self, payload: dict[str, object]) -> SendResult:
        try:
            response = self._client.post(
                self._url, headers={"Authorization": f"Bearer {self._token}"}, json=payload
            )
        except httpx2.TransportError:
            raise TransientError("provider_unavailable") from None
        try:
            data = response.json()
        except ValueError:
            data = None
        if response.is_error:
            error = data.get("error", {}) if isinstance(data, dict) else {}
            code = error.get("code") if isinstance(error, dict) else None
            if code == 131047:
                raise WindowClosed("window_closed")
            if (
                response.status_code == 429
                or response.status_code >= 500
                or code in (1, 2, 4, 17, 32, 613, 130429, 131016)
            ):
                raise TransientError("provider_unavailable")
            # El codigo de Meta (10 = sin acceso a la cuenta) no es secreto: ayuda a diagnosticar.
            suffix = f":{code}" if isinstance(code, int) else ""
            raise PermanentError(f"provider_rejected{suffix}")
        messages = data.get("messages") if isinstance(data, dict) else None
        first = messages[0] if isinstance(messages, list) and messages else None
        wamid = first.get("id") if isinstance(first, dict) else None
        if not isinstance(wamid, str) or not wamid:
            raise TransientError("provider_invalid_response")
        return SendResult(wamid)

    def close(self) -> None:
        self._client.close()
