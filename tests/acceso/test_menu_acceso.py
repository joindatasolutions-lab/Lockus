"""The access menu is data: options can be added without code and bad files fail loudly."""

import json

import pytest

from lockus.messaging.access_menu import load_menu, option_for, options_text


def option(number, key, label="Etiqueta"):
    return {"numero": number, "clave": key, "etiqueta": label, "despues_de_iniciar": "Texto"}


def write(tmp_path, options):
    path = tmp_path / "menu.json"
    path.write_text(
        json.dumps({"es-MX": {"saludo": "Hola", "opciones": options}}), encoding="utf-8"
    )
    return path


def test_shipped_menu_lists_platform_fleet_and_gps_equipment():
    _, options = load_menu()
    assert [(item.number, item.key) for item in options] == [
        (1, "plataforma"),
        (2, "flotilla"),
        (3, "equipos"),
    ]
    assert options_text().splitlines() == [
        "1. Dudas sobre la plataforma",
        "2. Información de tu flotilla",
        "3. Equipos GPS compatibles",
    ]
    assert option_for("1").key == "plataforma"
    assert option_for(" 2 ").key == "flotilla"
    assert option_for("3").key == "equipos"
    assert option_for("4") is None
    assert option_for("uno") is None


def test_new_entry_is_listed_and_accepted_with_no_code_change(tmp_path):
    greeting, options = load_menu(write(tmp_path, [option(1, "a"), option(2, "b"), option(3, "c")]))
    assert greeting == "Hola"
    assert [o.number for o in options] == [1, 2, 3]
    assert options[-1].key == "c"


@pytest.mark.parametrize(
    "options",
    [
        [option(1, "a"), option(1, "b")],
        [option(1, "a"), option(2, "a")],
        [option(1, "a"), option(3, "b")],
        [option(2, "a")],
        [],
    ],
)
def test_invalid_menu_files_fail_at_load(tmp_path, options):
    with pytest.raises(ValueError):
        load_menu(write(tmp_path, options))
