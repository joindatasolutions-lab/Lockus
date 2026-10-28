"""Cursor estable por fecha e id, sin almacenar estado en el servidor."""

import base64
import binascii
from datetime import datetime
from uuid import UUID

from lockus.core.problems import Problem


def decode_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        timestamp, identifier = (
            base64.b64decode(cursor, altchars=b"-_", validate=True).decode().split("|")
        )
        created = datetime.fromisoformat(timestamp)
        if created.tzinfo is None:
            raise ValueError
        return created, UUID(identifier)
    except ValueError, UnicodeError, binascii.Error:
        raise Problem(422, "validation_error") from None


def encode_cursor(created_at: datetime, identifier: UUID) -> str:
    return base64.urlsafe_b64encode(f"{created_at.isoformat()}|{identifier}".encode()).decode()
