"""Entorno Alembic: URL de Settings o del atributo de pruebas; descubre modelos."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool, text
from sqlalchemy.schema import SchemaItem

from lockus.core.config import get_settings
from lockus.db import models  # noqa: F401 -- registra todos los modelos
from lockus.db.base import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

partition_tables: set[tuple[str, str]] = set()


def include_object(
    obj: SchemaItem,
    name: str | None,
    type_: str,
    reflected: bool,
    compare_to: SchemaItem | None,
) -> bool:
    if type_ == "table":
        schema = getattr(obj, "schema", None) or "public"
        return name != "alembic_version" and (schema, name) not in partition_tables
    # Alembic no compara de forma fiable los indices sobre expresiones: el indice full-text de la
    # ayuda esta en el modelo y en su migracion, y test_nombres_espanol.py lo verifica.
    if type_ == "index":
        return name != "idx_articulos_ayuda_busqueda"
    return True


def run_migrations() -> None:
    url = config.attributes.get("url")
    if url is None:
        url = get_settings().DATABASE_URL
    if context.is_offline_mode():
        context.configure(
            url=url,
            target_metadata=Base.metadata,
            literal_binds=True,
            include_object=include_object,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_engine(
        url, poolclass=pool.NullPool, connect_args={"options": "-c timezone=UTC"}
    )
    try:
        with engine.connect() as connection:
            partition_tables.update(
                (row[0], row[1])
                for row in connection.execute(
                    text(
                        "SELECT n.nspname, c.relname FROM pg_class c "
                        "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE c.relispartition"
                    )
                )
            )
            # La inspeccion inicia una transaccion implicita; Alembic debe poseer la suya.
            connection.commit()
            context.configure(
                connection=connection,
                target_metadata=Base.metadata,
                include_object=include_object,
                compare_type=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
