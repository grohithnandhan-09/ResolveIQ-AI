"""Application configuration loaded from environment variables and runtime overrides."""

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central settings for ResolveIQ AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ResolveIQ AI"
    APP_ENV: str = "development"
    DEBUG: bool = True

    JWT_SECRET_KEY: str = "resolveiq-dev-secret-change-in-production-64chars-minimum"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "sqlite:///./resolveiq.db"
    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "https://resolveiq-frontend-qvpi.onrender.com"
    )

    # Optional seed password overrides (used only when seeding an empty DB)
    SEED_ADMIN_PASSWORD: str = "Admin@123"
    SEED_AGENT_PASSWORD: str = "Agent@123"
    SEED_CUSTOMER_PASSWORD: str = "Customer@123"

    # Groq LLM Configuration
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Hindsight by Vectorize Configuration
    HINDSIGHT_BASE_URL: str = "https://api.hindsight.vectorize.io"
    HINDSIGHT_API_KEY: str = ""
    HINDSIGHT_BANK_PREFIX: str = "resolveiq"

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]
        # Never allow wildcard origins when credentials are enabled
        return [o for o in origins if o != "*"]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    def validate_production_security(self) -> None:
        default_secret = "resolveiq-dev-secret-change-in-production-64chars-minimum"
        if self.is_production and (
            not self.JWT_SECRET_KEY
            or self.JWT_SECRET_KEY == default_secret
            or len(self.JWT_SECRET_KEY) < 32
        ):
            raise RuntimeError(
                "Insecure JWT_SECRET_KEY in production. "
                "Set a strong random JWT_SECRET_KEY (at least 32 characters)."
            )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
