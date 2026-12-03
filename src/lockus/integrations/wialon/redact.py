"""Remove Wialon credentials before persisting responses."""

SENSITIVE_KEYS = frozenset(
    {"token", "authhash", "auth_hash", "access_hash", "access_token", "eid", "sid", "at"}
)


def redact(value: object, secrets: tuple[str, ...] = ()) -> object:
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if str(key).lower() in SENSITIVE_KEYS else redact(item, secrets)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact(item, secrets) for item in value]
    if isinstance(value, str):
        for secret in secrets:
            if secret:
                value = value.replace(secret, "[REDACTED]")
    return value
