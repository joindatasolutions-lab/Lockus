"""CSV boundary validation, disconnected dry-run, and atomic idempotent import."""

import csv
from pathlib import Path

import pytest
from sqlalchemy import event, select

from lockus.cli import main
from lockus.db.engine import get_engine
from lockus.db.models.hardware import Hardware
from lockus.db.session import session_scope
from lockus.domain.hardware.seed import HardwareInput, load_hardware, seed_hardware

ROW = {
    "manufacturer": " Teltonika ",
    "model": " FMB920 ",
    "type": " GPS sintético ",
    "compat_status": "compatible_verificado",
    "evidence_url": "https://example.test/hardware",
    "checked_at": "2026-11-24",
    "review_status": "pendiente_revision",
    "notes": " Notas sintéticas ",
}


def write_csv(path, rows, *, encoding="utf-8", fields=None):
    with path.open("w", encoding=encoding, newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(ROW))
        writer.writeheader()
        writer.writerows(rows)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_hardware_seed_dry_run_no_connection(hardware_directory, monkeypatch, capsys, encoding):
    path = hardware_directory / "content" / "hardware" / "catalogo.csv"
    path.parent.mkdir(parents=True)
    write_csv(
        path, [ROW, {**ROW, "model": "SECOND", "review_status": "revisado"}], encoding=encoding
    )

    def forbidden():
        raise AssertionError("Dry-run must not open a DB connection")

    monkeypatch.setattr("lockus.domain.hardware.seed.session_scope", forbidden)
    monkeypatch.chdir(hardware_directory)
    assert main(["seed-hardware", "--dry-run"]) == 0
    assert "validados: 2" in capsys.readouterr().out
    row = load_hardware(path)[0]
    assert row.manufacturer == "Teltonika" and row.model == "FMB920"
    assert row.type == "GPS sintético" and row.notes == "Notas sintéticas"


@pytest.mark.parametrize(
    "changes",
    [
        {"compat_status": "compatible"},
        {"review_status": "approved"},
        {"model": "   "},
        {"checked_at": "yesterday"},
        {"evidence_url": "javascript:invalid"},
        {"extra": "not allowed"},
    ],
)
def test_hardware_invalid_csv_cancels_before_connection(hardware_directory, monkeypatch, changes):
    path = hardware_directory / "invalid.csv"
    rows = [ROW, {**ROW, "model": "SECOND", **changes}]
    write_csv(path, rows, fields=list(rows[1]))

    def forbidden():
        raise AssertionError("Invalid input must not open the database")

    monkeypatch.setattr("lockus.domain.hardware.seed.session_scope", forbidden)
    with pytest.raises(ValueError, match="invalido: invalid.csv"):
        seed_hardware(path)


def test_hardware_duplicate_csv_cancels_everything(hardware_directory, monkeypatch, capsys):
    path = hardware_directory / "content" / "hardware" / "catalogo.csv"
    path.parent.mkdir(parents=True)
    write_csv(path, [ROW, {**ROW, "manufacturer": "teltonika", "model": "fmb920"}])

    def forbidden():
        raise AssertionError("Duplicates must not open the database")

    monkeypatch.setattr("lockus.domain.hardware.seed.session_scope", forbidden)
    monkeypatch.chdir(hardware_directory)
    assert main(["seed-hardware", "--dry-run"]) == 1
    assert "duplicados" in capsys.readouterr().out
    with pytest.raises(ValueError, match="duplicados"):
        seed_hardware(path)


def test_repository_hardware_catalog_dry_run(monkeypatch):
    def forbidden():
        raise AssertionError("Repository validation must not connect")

    monkeypatch.setattr("lockus.domain.hardware.seed.session_scope", forbidden)
    rows = load_hardware(Path("content/hardware/catalogo.csv"))
    assert rows
    assert seed_hardware(dry_run=True) == len(rows)
    assert set(HardwareInput.model_fields) == set(ROW)


@pytest.mark.db
def test_hardware_seed_idempotent_case_insensitive(clean_db, hardware_directory):
    path = hardware_directory / "catalogo.csv"
    write_csv(path, [ROW])
    assert seed_hardware(path) == 1
    with session_scope() as db:
        original = db.scalar(select(Hardware))
        identity, created = original.id, original.created_at
    write_csv(
        path,
        [
            {
                **ROW,
                "manufacturer": "teltonika",
                "model": "fmb920",
                "notes": "Nueva",
                "review_status": "revisado",
                "compat_status": "no_verificado",
            }
        ],
    )
    assert seed_hardware(path, dry_run=True) == 1
    with session_scope() as db:
        assert db.scalar(select(Hardware)).review_status == "pendiente_revision"
    assert seed_hardware(path) == seed_hardware(path) == 1
    with session_scope() as db:
        rows = db.scalars(select(Hardware)).all()
        assert len(rows) == 1
        row = rows[0]
        assert (row.id, row.created_at) == (identity, created)
        assert (row.manufacturer, row.model, row.notes) == ("teltonika", "fmb920", "Nueva")
        assert row.review_status == "revisado" and row.compat_status == "no_verificado"


@pytest.mark.db
def test_hardware_import_rolls_back_all_rows_on_database_failure(clean_db, hardware_directory):
    path = hardware_directory / "catalogo.csv"
    write_csv(path, [ROW, {**ROW, "model": "SECOND"}])
    inserts = []

    def fail_second_insert(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO catalogo_hardware"):
            inserts.append(statement)
            if len(inserts) == 2:
                raise RuntimeError("Synthetic DB failure")

    engine = get_engine()
    event.listen(engine, "before_cursor_execute", fail_second_insert)
    try:
        with pytest.raises(RuntimeError, match="Synthetic DB failure"):
            seed_hardware(path)
    finally:
        event.remove(engine, "before_cursor_execute", fail_second_insert)
    with session_scope() as db:
        assert db.scalars(select(Hardware)).all() == []
