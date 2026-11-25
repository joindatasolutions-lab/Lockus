"""Validate the entire CSV before atomically upserting the hardware catalog."""

import csv
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.db.models.hardware import Hardware
from lockus.db.session import session_scope

CONTENT_FILE = Path("content/hardware/catalogo.csv")


class HardwareInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    manufacturer: str = Field(min_length=1, max_length=300)
    model: str = Field(min_length=1, max_length=300)
    type: str = Field(min_length=1, max_length=300)
    compat_status: Literal["compatible_verificado", "incompatible_con_evidencia", "no_verificado"]
    evidence_url: HttpUrl | None
    checked_at: date | None
    review_status: Literal["pendiente_revision", "revisado"]
    notes: str = Field(max_length=10000)

    @field_validator("evidence_url", "checked_at", mode="before")
    @classmethod
    def empty_as_none(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value


def load_hardware(path: Path) -> list[HardwareInput]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            fields = reader.fieldnames
            if (
                fields is None
                or len(fields) != len(HardwareInput.model_fields)
                or set(fields) != set(HardwareInput.model_fields)
            ):
                raise ValueError
            rows = [HardwareInput.model_validate(row) for row in reader]
    except OSError, UnicodeError, ValueError, csv.Error:
        # Do not echo untrusted CSV content in errors.
        raise ValueError(f"Catalogo de hardware invalido: {path.name}") from None
    keys = [(row.manufacturer.lower(), row.model.lower()) for row in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Hay modelos de hardware duplicados")
    return rows


def upsert_hardware(session: Session, rows: list[HardwareInput]) -> None:
    for row in rows:
        values = row.model_dump()
        values["evidence_url"] = str(row.evidence_url) if row.evidence_url else None
        statement = insert(Hardware).values(**values)
        session.execute(
            statement.on_conflict_do_update(
                index_elements=[func.lower(Hardware.manufacturer), func.lower(Hardware.model)],
                set_={
                    Hardware.manufacturer: statement.excluded.fabricante,
                    Hardware.model: statement.excluded.modelo,
                    Hardware.type: statement.excluded.tipo,
                    Hardware.compat_status: statement.excluded.estado_compatibilidad,
                    Hardware.evidence_url: statement.excluded.url_evidencia,
                    Hardware.checked_at: statement.excluded.verificado_en,
                    Hardware.review_status: statement.excluded.estado_revision,
                    Hardware.notes: statement.excluded.notas,
                    Hardware.is_active: True,
                    Hardware.updated_at: func.now(),
                },
            )
        )


def seed_hardware(path: Path = CONTENT_FILE, *, dry_run: bool = False) -> int:
    rows = load_hardware(path)
    if rows and not dry_run:
        with session_scope() as session:
            upsert_hardware(session, rows)
    return len(rows)
