"""Application configuration loaded from environment variables and runtime overrides."""

import warnings
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_DEFAULT_JWT_SECRET = "resolveiq-dev-secret-change-in-production-64chars-minimum"
_KNOWN_WEAK_PASSWORDS = frozenset(
    {
        "Admin@123",
        "Agent@123",
        "Customer@123",
        "password",
        "12345678",
        "admin",
        "changeme",
    }
)


class Settings(BaseSettings):
    """Central settings for ResolveIQ AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ResolveIQ AI"
    APP_ENV: str = "development"
    DEBUG: bool = False

    JWT_SECRET_KEY: str = _DEV_DEFAULT_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "sqlite:///./resolveiq.db"
    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "https://resolveiq-frontend-qvpi.onrender.com"
    )

    # Seed settings:
    # - In development, ALLOW_DEMO_SEED defaults to True if seed passwords are supplied
    #   or empty (development falls back only when NOT in production).
    # - In production, seeding is strictly disabled unless ALLOW_DEMO_SEED=true AND
    #   strong non-default SEED_*_PASSWORD environment variables are provided.
    ALLOW_DEMO_SEED: bool = False
    SEED_ADMIN_PASSWORD: str = ""
    SEED_AGENT_PASSWORD: str = ""
    SEED_CUSTOMER_PASSWORD: str = ""

    # Groq LLM Configuration
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Hindsight by Vectorize Configuration
    HINDSIGHT_BASE_URL: str = "https://api.hindsight.vectorize.io"
    HINDSIGHT_API_KEY: str = ""
    HINDSIGHT_BANK_PREFIX: str = "resolveiq"
    HINDSIGHT_STATUS_CACHE_SECONDS: int = 60

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]
        # Never allow wildcard origins when credentials are enabled
        return [o for o in origins if o != "*"]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    @property
    def normalized_database_url(self) -> str:
        """Normalize legacy postgres:// URLs from Render/Heroku for SQLAlchemy + psycopg."""
        url = (self.DATABASE_URL or "").strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    def validate_production_security(self) -> None:
        if not self.is_production:
            return
        if (
            not self.JWT_SECRET_KEY
            or self.JWT_SECRET_KEY == _DEV_DEFAULT_JWT_SECRET
            or len(self.JWT_SECRET_KEY) < 32
        ):
            raise RuntimeError(
                "Insecure JWT_SECRET_KEY in production. "
                "Set a strong random JWT_SECRET_KEY (at least 32 characters)."
            )
        if self.DEBUG:
            warnings.warn(
                "DEBUG is enabled while APP_ENV=production. Disable DEBUG in production.",
                RuntimeWarning,
                stacklevel=2,
            )
        if self.normalized_database_url.startswith("sqlite"):
            warnings.warn(
                "Using SQLite in production. Render free web services have ephemeral local "
                "filesystems; configure PostgreSQL DATABASE_URL for persistent storage.",
                RuntimeWarning,
                stacklevel=2,
            )
        if self.ALLOW_DEMO_SEED:
            for name, value in (
                ("SEED_ADMIN_PASSWORD", self.SEED_ADMIN_PASSWORD),
                ("SEED_AGENT_PASSWORD", self.SEED_AGENT_PASSWORD),
                ("SEED_CUSTOMER_PASSWORD", self.SEED_CUSTOMER_PASSWORD),
            ):
                if not value or len(value) < 10 or value in _KNOWN_WEAK_PASSWORDS:
                    raise RuntimeError(
                        f"{name} must be set to a strong non-default password (>=10 chars) "
                        "when ALLOW_DEMO_SEED=true in production."
                    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
