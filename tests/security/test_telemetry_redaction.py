"""Application values never leave in an exception event."""

import json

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
