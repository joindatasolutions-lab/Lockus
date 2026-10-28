"""Unidad de trabajo sincrona: commit al terminar, rollback ante cualquier error."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.orm import Session

from lockus.db.engine import get_engine


@contextmanager
def session_scope() -> Iterator[Session]:
    with Session(get_engine()) as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


def get_session() -> Iterator[Session]:
    with session_scope() as session:
        yield session
