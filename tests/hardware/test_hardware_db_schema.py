"""Migration registration and physical catalog constraints on temporary PostgreSQL."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from lockus.db.base import Base
from lockus.db.models.hardware import Hardware
from tests.hardware.conftest import hardware

pytestmark = pytest.mark.db


def test_hardware_schema_registered_spanish_global_and_unique(hardware_world):
    db, *_ = hardware_world
    table = Base.metadata.tables["catalogo_hardware"]
    assert table is Hardware.__table__
    assert "id_organizacion" not in table.columns
    db.add(hardware())
    db.commit()
    db.add(hardware("fmb920", manufacturer="TELTONIKA"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    names = (
        db.execute(
            text(
                "SELECT c.conname FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid "
                "WHERE t.relname = 'catalogo_hardware' AND c.contype = 'n'"
            )
        )
        .scalars()
        .all()
    )
    assert set(names) == {
        f"ob_catalogo_hardware_{column.name}" for column in table.columns if not column.nullable
    }


@pytest.mark.parametrize("field", ["review_status", "compat_status"])
def test_hardware_status_checks_enforced_by_database(hardware_world, field):
    db, *_ = hardware_world
    row = hardware()
    setattr(row, field, "invalid")
    db.add(row)
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
