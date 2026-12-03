"""Application values never leave in an exception event."""

import json

from lockus.core.logging import redact_secrets
from lockus.integrations.wialon.redact import redact
from lockus.security.telemetry import scrub_sentry_event


def test_exception_keeps_type_and_location_without_secret_values():
    secret = "SyntheticSecret89"
    event = {
        "message": secret,
        "logentry": {"formatted": secret},
        "extra": {"sql_parameters": secret},
        "breadcrumbs": {"values": [{"message": secret}]},
        "request": {"data": {"text": {"body": secret}}},
        "exception": {
            "values": [
                {
                    "type": "ValueError",
                    "value": secret,
                    "stacktrace": {
                        "frames": [
                            {"filename": "synthetic.py", "lineno": 42, "vars": {"password": secret}}
                        ]
                    },
                }
            ]
        },
    }
    cleaned = scrub_sentry_event(event, {})
    assert secret not in json.dumps(cleaned)
    value = cleaned["exception"]["values"][0]
    assert value["type"] == "ValueError"
    assert value["stacktrace"]["frames"] == [{"filename": "synthetic.py", "lineno": 42}]


def test_wialon_access_hash_is_redacted_in_queries_and_structured_fields():
    synthetic_hash = "0123456789abcdef" * 2
    event = {
        "path": f"/acceso/wialon/nonce/retorno?lang=es&access_hash={synthetic_hash}&svc_error=0",
        "query": {"access_hash": synthetic_hash},
    }
    safe = redact_secrets(None, "info", event)
    assert safe["path"].endswith("access_hash=[REDACTED]&svc_error=0")
    assert safe["query"] == {"access_hash": "[REDACTED]"}
    assert redact({"data": [{"access_hash": synthetic_hash}]}) == {
        "data": [{"access_hash": "[REDACTED]"}]
    }
