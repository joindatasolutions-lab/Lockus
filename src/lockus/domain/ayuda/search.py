"""Spanish full-text search, with audience filtering before ranking/limiting."""

from typing import Literal

from pydantic import BaseModel
from sqlalchemy import Text, cast, func, literal_column, select
from sqlalchemy.dialects.postgresql import TSQUERY
from sqlalchemy.orm import Session

from lockus.db.models.ayuda import SEARCH_VECTOR, HelpArticle


class HelpResult(BaseModel):
    titulo: str
    extracto: str
    fuente: str


class HelpSearchResponse(BaseModel):
    items: list[HelpResult]


def search_help(
    session: Session, query: str, audience: Literal["contacto", "operador"]
) -> list[HelpResult]:
    query = query.strip()
    if not query or len(query) > 300:
        raise ValueError("invalid_help_query")
    if audience not in {"contacto", "operador"}:
        raise ValueError("invalid_help_audience")
    vector = literal_column(SEARCH_VECTOR, type_=Text)
    # plainto_tsquery exige TODAS las palabras (A & B & C): una pregunta redactada distinto al
    # articulo no encontraria nada. Se usa O (A | B | C); el orden por relevancia pone primero
    # a los mejores resultados.
    all_terms = func.plainto_tsquery(literal_column("'spanish'::regconfig"), query)
    terms = cast(func.replace(cast(all_terms, Text), "&", "|"), TSQUERY)
    rows = session.execute(
        select(
            HelpArticle.title,
            func.ts_headline(
                literal_column("'spanish'::regconfig"),
                HelpArticle.body,
                terms,
                'MaxWords=70, MinWords=20, StartSel="", StopSel="", MaxFragments=1',
            ),
            HelpArticle.source,
        )
        .where(
            HelpArticle.is_active.is_(True),
            HelpArticle.audience.in_((audience, "ambos")),
            vector.op("@@")(terms),
        )
        .order_by(func.ts_rank_cd(vector, terms).desc(), HelpArticle.title, HelpArticle.id)
        .limit(3)
    ).all()
    return [
        HelpResult(titulo=title, extracto=excerpt, fuente=source) for title, excerpt, source in rows
    ]
