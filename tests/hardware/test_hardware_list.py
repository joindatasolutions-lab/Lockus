"""Listado general de fabricantes y nombres de modelos para preguntas amplias."""

import pytest
from sqlalchemy import select

from lockus.ai.tools import execute_tool
from lockus.db.models.ai import AIToolExecution
from lockus.domain.hardware.search import PARTIAL_LIST_NOTICE, is_generic_list_query
from tests.hardware.conftest import hardware

pytestmark = pytest.mark.db


def test_generic_list_returns_manufacturers_with_counts_and_partial_notice(hardware_world):
    db, tenant, contact, run = hardware_world
    db.add_all(
        [
            hardware("FMB920"),
            hardware("FMC130"),
            hardware("GV300", manufacturer="Queclink"),
            hardware("OCULTO", manufacturer="Oculto", is_active=False),
        ]
    )
    db.commit()
    result = execute_tool(tenant.id, contact.id, run.id, "buscar_hardware", {"query": "Lista"})
    assert result == {
        "fabricantes": [
            {"fabricante": "Queclink", "modelos": 1},
            {"fabricante": "Teltonika", "modelos": 2},
        ],
        "aviso": PARTIAL_LIST_NOTICE,
    }
    assert "muchos más" in result["aviso"]
    audit = db.scalar(select(AIToolExecution))
    assert audit.tool_name == "buscar_hardware" and audit.authorized
    assert audit.result_summary == "manufacturers:2"


def test_manufacturer_query_with_many_models_also_lists_their_names(hardware_world):
    db, tenant, contact, run = hardware_world
    db.add_all([hardware(f"MODEL{index}") for index in range(5)])
    db.commit()
    result = execute_tool(tenant.id, contact.id, run.id, "buscar_hardware", {"query": "Teltonika"})
    assert result["total"] == 5 and len(result["items"]) == 3
    assert result["modelos"] == [f"MODEL{index}" for index in range(5)]


def test_only_whole_generic_words_trigger_the_list():
    assert is_generic_list_query("  Lista ")
    assert not is_generic_list_query("lista de FMB920")
    assert not is_generic_list_query("Teltonika")
