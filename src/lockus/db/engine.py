"""Un pool sin overflow por proceso, con sesiones PostgreSQL en UTC."""

from functools import lru_cache

from sqlalchemy import URL, Engine, create_engine

from lockus.core.config import Settings, get_settings


def database_url(settings: Settings) -> str | URL:
    if settings.CLOUDSQL_INSTANCE_CONNECTION_NAME.strip():
        return URL.create(
            "postgresql+psycopg",
            username=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=settings.DB_NAME,
            query={"host": f"/cloudsql/{settings.CLOUDSQL_INSTANCE_CONNECTION_NAME}"},
        )
    if not settings.DATABASE_URL.strip():
        raise ValueError("La base de datos no esta configurada.")
    return settings.DATABASE_URL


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
