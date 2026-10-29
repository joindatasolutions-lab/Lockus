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
