"""Synthetic Markdown validation, no-write dry run, and idempotent upsert."""

from pathlib import Path

import pytest
from sqlalchemy import select

from lockus.cli import main
from lockus.db.models.ayuda import HelpArticle
from lockus.db.session import session_scope
from lockus.domain.ayuda.seed import load_articles, read_article, seed_help

SYNTHETIC = """---
titulo: "Artículo sintético"
fuente: 'Fuente de prueba: sintética'
audiencia: ambos
activo: true
---

Cuerpo sintético para las pruebas de importación.
"""


def test_seed_dry_run_validates_all_without_opening_database(
    article_directory, monkeypatch, capsys
):
    directory = article_directory / "content" / "ayuda"
    directory.mkdir(parents=True)
    for name in ("README.md", "_plantilla.md"):
        (directory / name).write_text(
            "Excluded: deliberately invalid front matter", encoding="utf-8"
        )
    (directory / "one.md").write_text(SYNTHETIC, encoding="utf-8")
    (directory / "two.md").write_text(
        SYNTHETIC.replace("Artículo sintético", "Otro sintético"), encoding="utf-8"
    )

    def no_connection():
        raise AssertionError("dry-run must not connect or write")

    monkeypatch.setattr("lockus.domain.ayuda.seed.session_scope", no_connection)
    monkeypatch.chdir(article_directory)
    assert main(["seed-ayuda", "--dry-run"]) == 0
    assert "validados: 2" in capsys.readouterr().out
    (directory / "two.md").write_text(SYNTHETIC.replace("ambos", "unknown"), encoding="utf-8")
    assert main(["seed-ayuda", "--dry-run"]) == 1
    assert "two.md" in capsys.readouterr().out


@pytest.mark.parametrize(
    "content",
    [
        "No front matter",
        SYNTHETIC.replace("audiencia: ambos\n", ""),
        SYNTHETIC.replace("ambos", "operator"),
        SYNTHETIC.replace("activo: true", "activo: yes"),
        SYNTHETIC.replace("activo: true", 'activo: "true"'),
        SYNTHETIC.replace("audiencia: ambos", "audiencia: ambos\naudiencia: contacto"),
        SYNTHETIC.replace("activo: true", "activo: true\ntenant_id: synthetic"),
        SYNTHETIC.split("\n\n")[0] + "\n",
        SYNTHETIC.replace('"Artículo sintético"', '"   "'),
    ],
)
def test_invalid_synthetic_front_matter_is_rejected(article_directory, content):
    path = article_directory / "invalid.md"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="invalid.md"):
        read_article(path)


def test_duplicate_title_rejected_before_writes(article_directory):
    for name in ("one.md", "two.md"):
        (article_directory / name).write_text(SYNTHETIC, encoding="utf-8")
    with pytest.raises(ValueError, match="duplicados"):
        load_articles(article_directory)


def test_repository_content_is_valid_and_has_no_credentials():
    directory = Path("content/ayuda")
    assert (directory / "README.md").exists() and (directory / "_plantilla.md").exists()
    excluded = {"readme.md", "_plantilla.md"}
    articles = [p for p in directory.glob("*.md") if p.name.casefold() not in excluded]
    assert seed_help(directory, dry_run=True) == len(articles)
    bom, carriage_return = chr(0xFEFF), chr(13)
    for path in articles:
        text = path.read_text(encoding="utf-8")
        assert bom not in text and carriage_return not in text, path.name
        for forbidden in ("sk-", "Bearer ", "AKIA", "PRIVATE KEY"):
            assert forbidden not in text, (path.name, forbidden)


@pytest.mark.db
def test_seed_upserts_by_title_and_dry_run_keeps_existing_row(clean_db, article_directory):
    path = article_directory / "synthetic.md"
    path.write_text(SYNTHETIC, encoding="utf-8")
    assert seed_help(article_directory) == 1
    with session_scope() as db:
        original = db.scalar(select(HelpArticle))
        original_id = original.id
        created = original.created_at
    path.write_text(
        SYNTHETIC.replace("Cuerpo sintético", "Contenido actualizado")
        .replace("Fuente de prueba: sintética", "Fuente actualizada")
        .replace("ambos", "operador")
        .replace("true", "false"),
        encoding="utf-8",
    )
    assert seed_help(article_directory, dry_run=True) == 1
    with session_scope() as db:
        assert db.scalar(select(HelpArticle)).is_active
    assert seed_help(article_directory) == 1
    assert seed_help(article_directory) == 1
    with session_scope() as db:
        rows = db.scalars(select(HelpArticle)).all()
        assert len(rows) == 1
        row = rows[0]
        assert row.id == original_id and row.created_at == created
        assert row.body.startswith("Contenido actualizado")
        assert row.source == "Fuente actualizada"
        assert row.audience == "operador" and not row.is_active
