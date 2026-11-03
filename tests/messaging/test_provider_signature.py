import hashlib
import hmac

from lockus.messaging.fake import FakeWhatsAppProvider
from lockus.messaging.signature import verify_signature


def test_signature_uses_raw_body() -> None:
    body = b'{ "synthetic": true }'
    signature = "sha256=" + hmac.new(b"synthetic-secret", body, hashlib.sha256).hexdigest()
    assert verify_signature(body, signature, "synthetic-secret")
    assert not verify_signature(b'{"synthetic":true}', signature, "synthetic-secret")
    assert not verify_signature(body, "", "synthetic-secret")


def test_fake_records_messages() -> None:
    fake = FakeWhatsAppProvider()
    assert fake.send_text("+5215555555555", "synthetic").wamid.startswith("wamid.FAKE.")
    assert len(fake.sent) == 1


def test_rejection_keeps_meta_error_code() -> None:
    import httpx2
    import pytest

    from lockus.messaging.meta import MetaCloudProvider
    from lockus.messaging.provider import PermanentError

    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(400, json={"error": {"code": 10, "message": "sin acceso"}})

    provider = MetaCloudProvider("v26.0", "123", "token", httpx2.MockTransport(handler))
    with pytest.raises(PermanentError) as caught:
        provider.send_text("+573000000000", "hola")
    assert caught.value.code == "provider_rejected:10"
    assert "token" not in caught.value.code
