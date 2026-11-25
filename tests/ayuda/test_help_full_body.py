"""El agente recibe el articulo completo, no un fragmento, y el prompt pide texto plano."""

from pathlib import Path

import pytest

from lockus.db.models.ayuda import HelpArticle
from lockus.domain.ayuda import search as search_module
from lockus.domain.ayuda.search import MAX_EXCERPT_CHARS, search_help

pytestmark = pytest.mark.db


def make_article(title: str, body: str) -> HelpArticle:
    return HelpArticle(
        title=title, body=body, source="Fuente sintética", audience="contacto", is_active=True
    )


def test_short_article_is_returned_whole(help_world):
    db, *_ = help_world
    body = " ".join(f"paso{n} de la guía sintética" for n in range(40))
    db.add(make_article("Guía completa", body))
    db.commit()
    (result,) = search_help(db, "guía", "contacto")
    assert result.extracto == body


def test_very_long_article_is_cut_at_a_word_boundary(help_world):
    db, *_ = help_world
    body = " ".join(["palabra"] * 600) + " guía"
    assert len(body) > MAX_EXCERPT_CHARS
    db.add(make_article("Guía larguísima", body))
    db.commit()
    (result,) = search_help(db, "guía larguísima", "contacto")
    assert len(result.extracto) <= MAX_EXCERPT_CHARS
    assert body.startswith(result.extracto)
    assert result.extracto.endswith("palabra")


def test_prompt_asks_for_plain_text_without_links_and_uses_hardware_tool():
    prompt = (
        Path(search_module.__file__).parents[2] / "ai" / "prompts" / "system_v3.md"
    ).read_text(encoding="utf-8")
    assert "texto plano" in prompt
    assert "No mandes a la persona a una página web" in prompt
    assert "buscar_hardware" in prompt
    assert "Cita el título y la fuente" not in prompt
