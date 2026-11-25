"""Exact model matching with word boundaries, never fuzzy or prefix matching."""

from datetime import date

from pydantic import BaseModel
from sqlalchemy import Boolean, func, literal, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from lockus.db.models.hardware import Hardware

NO_MATCH_NOTICE = (
    "no tengo un registro verificado de ese modelo; eso NO significa que sea incompatible; "
    "confirma con soporte o en el listado oficial https://wialon.com/es/gps-hardware"
)


class HardwareResult(BaseModel):
    fabricante: str
    modelo: str
    tipo: str
    estado_compatibilidad: str
    estado_revision: str
    fuente: str | None
    verificado_en: date | None
    notas: str


def _matches(query: str) -> ColumnElement[bool]:
    if not query.strip() or len(query) > 300:
        raise ValueError("invalid_hardware_query")
    # Escape stored model names too: punctuation is literal, never a regex operator.
    escaped_model = func.regexp_replace(Hardware.model, r"([\\.^$|?*+()\[\]{}])", r"\\\1", "g")
    model_pattern = func.concat(literal(r"(^|\W)"), escaped_model, literal(r"($|\W)"))
    return Hardware.is_active.is_(True) & or_(
        func.lower(Hardware.manufacturer) == query.strip().lower(),
        literal(query).op("~*", return_type=Boolean)(model_pattern),
    )


def count_hardware_matches(session: Session, query: str) -> int:
    return session.scalar(select(func.count()).select_from(Hardware).where(_matches(query))) or 0


def search_hardware(session: Session, query: str) -> list[HardwareResult]:
    rows = session.scalars(
        select(Hardware)
        .where(_matches(query))
        .order_by(func.lower(Hardware.manufacturer), func.lower(Hardware.model), Hardware.id)
        .limit(3)
    ).all()
    return [
        HardwareResult(
            fabricante=row.manufacturer,
            modelo=row.model,
            tipo=row.type,
            estado_compatibilidad=row.compat_status,
            estado_revision=row.review_status,
            fuente=row.evidence_url,
            verificado_en=row.checked_at,
            notas=row.notes,
        )
        for row in rows
    ]


GENERIC_LIST_QUERIES = frozenset(
    {"lista", "listado", "todos", "todo", "marcas", "fabricantes", "dispositivos", "equipos"}
)
PARTIAL_LIST_NOTICE = (
    "Este es el listado parcial que tenemos registrado; Wialon es compatible con muchos más "
    "equipos. Para confirmar uno en concreto, pide la marca y el modelo."
)
MAX_LISTED_MODELS = 40


def is_generic_list_query(query: str) -> bool:
    return query.strip().lower() in GENERIC_LIST_QUERIES


def list_manufacturers(session: Session) -> list[tuple[str, int]]:
    rows = session.execute(
        select(Hardware.manufacturer, func.count())
        .where(Hardware.is_active.is_(True))
        .group_by(Hardware.manufacturer)
        .order_by(func.lower(Hardware.manufacturer))
    ).all()
    return [(name, int(count)) for name, count in rows]


def list_model_names(session: Session, manufacturer: str) -> list[str]:
    return list(
        session.scalars(
            select(Hardware.model)
            .where(
                Hardware.is_active.is_(True),
                func.lower(Hardware.manufacturer) == manufacturer.strip().lower(),
            )
            .order_by(func.lower(Hardware.model))
            .limit(MAX_LISTED_MODELS)
        ).all()
    )
