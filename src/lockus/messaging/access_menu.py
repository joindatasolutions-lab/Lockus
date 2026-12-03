"""Fixed greeting and numbered menu shown before any credential is requested."""

import json
from dataclasses import dataclass
from pathlib import Path

from lockus.core.config import get_settings


@dataclass(frozen=True)
class MenuOption:
    number: int
    key: str
    label: str
    after_login: str


def _load(raw: dict[str, object]) -> tuple[str, tuple[MenuOption, ...]]:
    greeting = str(raw["saludo"])
    items = raw["opciones"]
    assert isinstance(items, list)
    options = tuple(
        MenuOption(
            number=int(item["numero"]),
            key=str(item["clave"]),
            label=str(item["etiqueta"]),
            after_login=str(item["despues_de_iniciar"]),
        )
        for item in items
    )
    numbers = [option.number for option in options]
    if not options or numbers != list(range(1, len(options) + 1)):
        raise ValueError("access_menu: numbers must be consecutive from 1")
    if len({option.key for option in options}) != len(options):
        raise ValueError("access_menu: keys must be unique")
    return greeting, options


def load_menu(path: Path | None = None) -> tuple[str, tuple[MenuOption, ...]]:
    file = path or Path(__file__).with_name("access_menu.json")
    return _load(json.loads(file.read_text(encoding="utf-8"))["es-MX"])


GREETING, OPTIONS = load_menu()


def options_text() -> str:
    lines = [f"{option.number}. {option.label}" for option in OPTIONS]
    if get_settings().WIALON_INGRESS_PUBLIC_URL:
        lines.append("4. Entrar con Wialon")
        lines.append(
            "Para entrar con usuario y contrase\u00f1a de LOCKUS, elige una de las opciones 1 a 3."
        )
    return "\n".join(lines)


def option_for(text: str) -> MenuOption | None:
    """Return the option whose number is the whole message, ignoring spaces."""
    answer = text.strip()
    return next((o for o in OPTIONS if answer == str(o.number)), None)


def after_login_text(key: str | None) -> str:
    return next((o.after_login for o in OPTIONS if o.key == key), "")
