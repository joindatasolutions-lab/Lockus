"""Un pool sin overflow por proceso, con sesiones PostgreSQL en UTC."""

from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine

from lockus.core.config import Settings, get_settings


def database_url(settings: Settings) -> str | URL:
    # DATABASE_URL (proxy local o servicio de CI) gana: .env local tambien trae el nombre
    # de la instancia, que solo sirve para el socket de Cloud Run, donde DATABASE_URL va vacia.
    if settings.DATABASE_URL.strip():
        return settings.DATABASE_URL
    if settings.CLOUDSQL_INSTANCE_CONNECTION_NAME.strip():
        return URL.create(
            "postgresql+psycopg",
            username=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=settings.DB_NAME,
            query={"host": f"/cloudsql/{settings.CLOUDSQL_INSTANCE_CONNECTION_NAME}"},
        )
    raise ValueError("La base de datos no esta configurada.")


def build_engine(settings: Settings) -> Engine:
    return create_engine(
        database_url(settings),
        pool_size=settings.DB_POOL_SIZE_MAX,
        max_overflow=0,
        pool_timeout=settings.DB_POOL_TIMEOUT_SECONDS,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 2, "options": "-c timezone=UTC"},
        hide_parameters=True,
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return build_engine(get_settings())
