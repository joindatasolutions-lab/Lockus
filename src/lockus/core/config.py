"""Unica fuente de configuracion y de entornos para subprocesos."""

import os
from decimal import Decimal
from functools import lru_cache
from typing import Literal, Self

from cryptography.fernet import Fernet
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

type ServiceName = Literal[
    "platform-api", "integration-ingress", "event-worker", "messaging-worker"
]


class Settings(BaseSettings):
    """Fakes por defecto; los requisitos de cloud dependen del proveedor activo."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    ENVIRONMENT: Literal["local", "test", "cloud"] = "local"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOCKUS_SERVICE: ServiceName = "platform-api"
    PORT: int = Field(default=8000, ge=1, le=65535)
    PUBLIC_BASE_URL: str = "http://localhost:8000"
    STATIC_DIR: str = "frontend/dist"
    GCP_PROJECT_ID: str = ""
    GCP_REGION: str = "us-central1"
    CLOUDSQL_INSTANCE_CONNECTION_NAME: str = ""
    DB_INSTANCE: str = "lockus-db"
    DATABASE_URL: str = Field(default="", repr=False)
    TEST_DATABASE_URL: str = Field(default="", repr=False)
    DB_USER: str = "lockus_app"
    DB_NAME: str = "lockus"
    DB_PASSWORD: str = Field(default="", repr=False)
    DB_POOL_SIZE_MAX: int = 3
    DB_POOL_TIMEOUT_SECONDS: int = 5
    COOKIE_SECURE: bool = False
    SESSION_IDLE_MINUTES: int = 480
    SESSION_ABSOLUTE_HOURS: int = 12
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_WINDOW_SECONDS: int = 900
    # Clave ficticia publica, exclusiva de local/test (32 bytes codificados en base64).
    PASSWORD_ENCRYPTION_KEY: str = Field(
        default="bG9jYWwtdGVzdC1vbmx5LW5vdC1hLXNlY3JldC0wMDA=", repr=False
    )
    SEED_DEV_PASSWORD: str = Field(default="Local-Only-Change-Me-1", repr=False)
    BOOTSTRAP_SUPER_ADMIN_EMAIL: str = ""
    BOOTSTRAP_SUPER_ADMIN_PASSWORD: str = Field(default="", repr=False)
    INTERNAL_AUTH_MODE: Literal["shared_secret", "oidc"] = "shared_secret"
    INTERNAL_DEV_TOKEN: str = Field(default="local-internal-token", repr=False)
    INTERNAL_OIDC_AUDIENCE: str = ""
    INTERNAL_OIDC_SERVICE_ACCOUNT: str = ""
    PUBSUB_MODE: Literal["fake", "gcp"] = "fake"
    PUBSUB_TOPIC_INBOUND: str = "lockus-inbound-events"
    PUBSUB_TOPIC_OUTBOUND: str = "lockus-outbound-events"
    PUBSUB_TOPIC_INBOUND_RAW: str = "lockus-inbound-raw"
    PUBSUB_TOPIC_DLQ: str = "lockus-dlq"
    OUTBOX_MAX_ATTEMPTS: int = 6
    OUTBOX_LEASE_SECONDS: int = 60
    OUTBOX_BACKOFF_BASE_SECONDS: int = 5
    OUTBOX_BACKOFF_CAP_SECONDS: int = 900
    SENDING_TIMEOUT_SECONDS: int = 300
    STALE_ALERT_SECONDS_DEFAULT: int = 1800
    SILENCE_ALERT_MINUTES: int = 30
    INGRESS_AUTH_CACHE_SECONDS: int = Field(default=300, ge=0)
    RETENTION_RAW_DAYS: int = 90
    RETENTION_GPS_MONTHS: int = 24
    RETENTION_MESSAGES_MONTHS: int = 12
    RETENTION_USAGE_MONTHS: int = 24
    WIALON_MODE: Literal["fake", "live"] = "fake"
    WIALON_BASE_URL: str = ""
    WIALON_LOGIN_URL: str = "https://hosting.wialon.com/login.html"
    WIALON_LOGIN_CLIENT_ID: str = "Lockus"
    WIALON_INGRESS_PUBLIC_URL: str = ""
    WIALON_TOKEN_MAIN: str = Field(default="", repr=False)
    WIALON_WEBHOOK_KEY_MAIN: str = Field(default="", repr=False)
    WHATSAPP_PROVIDER: Literal["fake", "meta"] = "fake"
    WHATSAPP_SESSION_HOURS: int = Field(default=24, gt=0)
    WHATSAPP_KEY_VALID_DAYS: int = Field(default=30, gt=0)
    WHATSAPP_ACCESS_MAX_ATTEMPTS: int = Field(default=5, gt=0)
    WHATSAPP_ACCESS_WINDOW_MINUTES: int = Field(default=15, gt=0)
    WHATSAPP_ACCESS_PROMPTS_PER_DAY: int = Field(default=30, gt=0)
    WHATSAPP_PUBLIC_NUMBER: str = Field(default="", pattern=r"^(?:\+[1-9][0-9]{7,14})?$")
    META_GRAPH_VERSION: str = "v26.0"
    META_PHONE_NUMBER_ID: str = ""
    META_ACCESS_TOKEN: str = Field(default="", repr=False)
    META_APP_SECRET: str = Field(default="", repr=False)
    META_WEBHOOK_VERIFY_TOKEN: str = Field(default="", repr=False)
    AI_PROVIDER: Literal["fake", "openai"] = "fake"
    AI_PROMPT_VERSION: Literal["v1", "v2", "v3", "v4"] = "v4"
    OPENAI_API_KEY: str = Field(default="", repr=False)
    OPENAI_MODEL: str = ""
    AI_TIMEOUT_SECONDS: int = 20
    AI_MAX_TOOL_ITERATIONS: int = 4
    AI_MAX_HISTORY_MESSAGES: int = Field(default=10, ge=0)
    AI_MAX_HISTORY_CHARS: int = Field(default=4000, ge=0)
    AI_STALE_NOTICE_SECONDS: int = 600
    AI_DAILY_USD_CAP_DEFAULT: Decimal = Decimal("5.00")
    # Respaldo del tope en USD: sigue frenando aunque falten tarifas oficiales.
    AI_DAILY_RUNS_CAP_DEFAULT: int = 200
    SENTRY_DSN: str = Field(default="", repr=False)
    SENTRY_ENVIRONMENT: str = "local"
    LOAD_P95_MS: int = 500
    LOADTEST_WEBHOOK_KEY: str = Field(default="local-load-test-key", repr=False)

    @model_validator(mode="after")
    def validate_cloud(self) -> Self:
        missing_key = self.ENVIRONMENT == "cloud" and (
            "PASSWORD_ENCRYPTION_KEY" not in self.model_fields_set
            or type(self).model_fields["PASSWORD_ENCRYPTION_KEY"].default
            == self.PASSWORD_ENCRYPTION_KEY
        )
        try:
            Fernet(self.PASSWORD_ENCRYPTION_KEY.encode("ascii"))
        except ValueError, UnicodeError:
            raise ValueError("PASSWORD_ENCRYPTION_KEY debe ser una clave Fernet valida") from None
        if self.ENVIRONMENT != "cloud":
            return self
        problems: list[str] = ["PASSWORD_ENCRYPTION_KEY"] if missing_key else []
        if not self.COOKIE_SECURE:
            problems.append("COOKIE_SECURE=true")
        if self.INTERNAL_AUTH_MODE != "oidc":
            problems.append("INTERNAL_AUTH_MODE=oidc")
        required: list[str] = []
        if self.WIALON_MODE == "live":
            required.append("WIALON_BASE_URL")
        if self.WHATSAPP_PROVIDER == "meta":
            required.extend(
                (
                    "META_PHONE_NUMBER_ID",
                    "META_ACCESS_TOKEN",
                    "META_APP_SECRET",
                    "META_WEBHOOK_VERIFY_TOKEN",
                )
            )
        if self.AI_PROVIDER == "openai":
            required.extend(("OPENAI_API_KEY", "OPENAI_MODEL"))
        problems.extend(name for name in required if not str(getattr(self, name)).strip())
        if problems:
            raise ValueError("Configuracion cloud requerida: " + ", ".join(problems))
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """En test no se carga el archivo local, que puede contener secretos reales."""
    if os.environ.get("ENVIRONMENT", "").lower() == "test":
        return Settings(_env_file=None)
    return Settings()


def child_env(overrides: dict[str, str]) -> dict[str, str]:
    """Copia el entorno sin modificar el proceso padre."""
    return {**os.environ, **overrides}


def resolve_secret(ref: str) -> str:
    """Resolve a secret by environment variable name without exposing its value."""
    value = os.environ.get(ref)
    if not value:
        raise ValueError("Secret reference is unavailable")
    return value
