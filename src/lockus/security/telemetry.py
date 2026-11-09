"""Keep exception locations in telemetry without application values or bodies."""

from sentry_sdk.types import Event, Hint


def scrub_sentry_event(event: Event, _hint: Hint) -> Event:
    # Exception messages, SQL parameters and HTTP breadcrumbs can contain secrets.
    event.pop("message", None)
    event.pop("logentry", None)
    event.pop("extra", None)
    event.pop("breadcrumbs", None)
    event.pop("request", None)
    exception = event.get("exception")
    if exception:
        for value in exception.get("values", []):
            value["value"] = "***"
            stack = value.get("stacktrace")
            if stack:
                for frame in stack.get("frames", []):
                    frame.pop("vars", None)
    return event
