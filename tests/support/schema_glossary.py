"""Expectativas del esquema tomadas del glosario normativo, sin duplicar sus nombres."""

import re
from functools import cache
from pathlib import Path

GLOSSARY = Path(__file__).resolve().parents[2] / ".claude/rules/database.md"


@cache
def schema_names(kind: str) -> dict[str, str]:
    section = GLOSSARY.read_text(encoding="utf-8").split("## Nombres en espanol\n", 1)[1]
    rows = re.findall(r"^\| (\w+) \| `([^`]+)` \| `([^`]+)` \|$", section, re.MULTILINE)
    names = {old: new for row_kind, old, new in rows if row_kind == kind}
    assert names, f"Glosario vacio para {kind}"
    for old, new in names.items():
        assert all(re.fullmatch(r"[a-z][a-z_0-9]*", part) for part in new.split("."))
        assert all(len(part.encode("ascii")) <= 63 for part in new.split(".")), (old, new)
    return names


def schema_columns(old_table: str) -> tuple[str, dict[str, str]]:
    table = schema_names("tabla")[old_table]
    columns = {
        old.split(".")[1]: new.split(".")[1]
        for old, new in schema_names("columna").items()
        if old.startswith(f"{old_table}.")
    }
    assert columns
    return table, columns
