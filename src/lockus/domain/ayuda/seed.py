"""Validate scalar Markdown front matter before atomically importing curated help."""

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from lockus.db.models.ayuda import HelpArticle
from lockus.db.session import session_scope

CONTENT_DIRECTORY = Path("content/ayuda")


class ArticleInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, populate_by_name=False)

    title: str = Field(alias="titulo", min_length=1, max_length=300)
    source: str = Field(alias="fuente", min_length=1, max_length=2000)
    audience: Literal["contacto", "operador", "ambos"] = Field(alias="audiencia")
    is_active: bool = Field(alias="activo", strict=True)
    body: str = Field(alias="cuerpo", min_length=1, max_length=100000)


def read_article(path: Path) -> ArticleInput:
    """Small explicit scalar format: no YAML objects, tags, aliases or implicit types."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        if not lines or lines[0] != "---":
            raise ValueError
        end = lines.index("---", 1)
        values: dict[str, object] = {}
        for line in lines[1:end]:
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, separator, raw = line.partition(":")
            key, raw = key.strip(), raw.strip()
            if (
                not separator
                or key not in {"titulo", "fuente", "audiencia", "activo"}
                or key in values
            ):
                raise ValueError
            if key == "activo":
                if raw not in {"true", "false"}:
                    raise ValueError
                values[key] = raw == "true"
            elif raw.startswith('"'):
                value = json.loads(raw)
                if not isinstance(value, str):
                    raise ValueError
                values[key] = value
            elif raw.startswith("'"):
                if len(raw) < 2 or not raw.endswith("'"):
                    raise ValueError
                values[key] = raw[1:-1].replace("''", "'")
            else:
                values[key] = raw
        values["cuerpo"] = "\n".join(lines[end + 1 :])
        return ArticleInput.model_validate(values)
    except OSError, UnicodeError, ValueError, ValidationError:
        # Never echo article bodies or front matter in a validation error.
        raise ValueError(f"Articulo de ayuda invalido: {path.name}") from None


def load_articles(directory: Path) -> list[ArticleInput]:
    if not directory.is_dir():
        raise ValueError("No existe el directorio de ayuda")
    articles = [
        read_article(path)
        for path in sorted(directory.glob("*.md"))
        if path.name.casefold() not in {"readme.md", "_plantilla.md"}
    ]
    titles = [article.title for article in articles]
    if len(titles) != len(set(titles)):
        raise ValueError("Hay titulos de ayuda duplicados")
    return articles


def upsert_articles(session: Session, articles: list[ArticleInput]) -> None:
    for article in articles:
        statement = insert(HelpArticle).values(**article.model_dump())
        session.execute(
            statement.on_conflict_do_update(
                index_elements=[HelpArticle.title],
                set_={
                    HelpArticle.body: statement.excluded.cuerpo,
                    HelpArticle.source: statement.excluded.fuente,
                    HelpArticle.audience: statement.excluded.audiencia,
                    HelpArticle.is_active: statement.excluded.activo,
                    HelpArticle.updated_at: func.now(),
                },
            )
        )


def seed_help(directory: Path = CONTENT_DIRECTORY, *, dry_run: bool = False) -> int:
    articles = load_articles(directory)
    if articles and not dry_run:
        with session_scope() as session:
            upsert_articles(session, articles)
    return len(articles)
