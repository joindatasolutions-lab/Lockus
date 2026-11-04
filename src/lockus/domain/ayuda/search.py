"""Spanish full-text search, with audience filtering before ranking/limiting."""

from typing import Literal

from pydantic import BaseModel
from sqlalchemy import Text, func, literal_column, select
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
    terms = func.plainto_tsquery(literal_column("'spanish'::regconfig"), query)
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
