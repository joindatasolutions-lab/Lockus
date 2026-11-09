"""Ephemeral encrypted Meta queue bodies; no plaintext capture is persisted."""

import json
from typing import cast

from lockus.core.problems import Problem
from lockus.security.password_vault import decrypt_password, encrypt_password


def seal_meta_item(item: dict[str, object]) -> dict[str, object]:
    """Encrypt the entire item, including unexpected message types and captions."""
    return {"encrypted_item": encrypt_password(json.dumps(item, ensure_ascii=False))}


def open_meta_item(payload: dict[str, object]) -> dict[str, object]:
    """Decrypt only in worker memory; tolerate preexisting queue rows."""
    encrypted = payload.get("encrypted_item")
    if isinstance(encrypted, str):
        try:
            item = json.loads(decrypt_password(encrypted))
        except ValueError, Problem:
            raise ValueError("invalid_meta_payload") from None
    else:
        item = payload.get("item")
    if not isinstance(item, dict):
        raise ValueError("invalid_meta_payload")
    return cast(dict[str, object], item)


def redact_meta_payload(payload: dict[str, object]) -> dict[str, object]:
    """Discard the encrypted body once processing completes."""
    return {"kind": payload.get("kind"), "item": "***"}
