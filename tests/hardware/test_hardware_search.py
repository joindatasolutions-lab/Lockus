"""Whole-model matches, manufacturer totals, and active catalog filtering."""

import pytest

from lockus.domain.hardware.search import count_hardware_matches, search_hardware
from tests.hardware.conftest import hardware

pytestmark = pytest.mark.db


@pytest.mark.parametrize(
    "query,expected",
    [
        ("FMB920", ["FMB920"]),
        ("¿Funciona el fmb920 con Wialon?", ["FMB920"]),
        ("FMB9200", ["FMB9200"]),
        ("FMB92", []),
        ("Teltonika FMB92000", []),
        ("XFMB920", []),
        ("FMB920_extra", []),
        ("%_.*", []),
    ],
)
def test_hardware_model_tokens_are_exact(hardware_world, query, expected):
    db, *_ = hardware_world
    db.add_all([hardware(), hardware("FMB9200")])
    db.commit()
    rows = search_hardware(db, query)
    assert [row.modelo for row in rows] == expected
    for row in rows:
        assert set(row.model_dump()) == {
            "fabricante",
            "modelo",
            "tipo",
            "estado_compatibilidad",
            "estado_revision",
            "fuente",
            "verificado_en",
            "notas",
        }
        assert row.fuente == "https://example.test/hardware"


def test_hardware_manufacturer_limits_and_counts_active_models(hardware_world):
    db, *_ = hardware_world
    db.add_all(
        [
            *[hardware(f"MODEL{index}") for index in range(5)],
            hardware("INACTIVE", is_active=False),
            hardware("OTHER", manufacturer="Otro"),
        ]
    )
    db.commit()
    assert [row.modelo for row in search_hardware(db, " tELTONIKA ")] == [
        "MODEL0",
        "MODEL1",
        "MODEL2",
    ]
    assert count_hardware_matches(db, "Teltonika") == 5
    assert search_hardware(db, "Teltoni") == []
    assert search_hardware(db, "INACTIVE") == []


@pytest.mark.parametrize("model", ["A+B", "GPS.1", "GPS(4G)", "GPS[1]", "GPS\\1"])
def test_hardware_model_regex_characters_are_literal(hardware_world, model):
    db, *_ = hardware_world
    db.add(hardware(model))
    db.commit()
    assert [row.modelo for row in search_hardware(db, f"¿Sirve {model}?")] == [model]
    assert search_hardware(db, "AAB GPSX1 GPS4G GPS1") == []


@pytest.mark.parametrize("query", ["", "   ", "x" * 301, " " * 300 + "x"])
def test_hardware_invalid_queries(hardware_world, query):
    db, *_ = hardware_world
    with pytest.raises(ValueError, match="^invalid_hardware_query$"):
        search_hardware(db, query)
