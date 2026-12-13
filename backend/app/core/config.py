import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


def normalize_postgres_url(url: str) -> str:
    """Normalize postgres/postgresql connection URIs to use sync psycopg v3."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def validate_test_database_isolation(database_url: str, test_database_url: str) -> None:
    """Ensure pytest never runs destructive fixtures against dev/prod or placeholder URIs."""
    is_placeholder = (
        not test_database_url
        or "USER:PASSWORD" in test_database_url
        or "TEST_HOST" in test_database_url
    )
    if is_placeholder:
        raise ValueError(
            "TEST_DATABASE_URL is not configured. Set a real Supabase test DB URL in backend/.env."
        )
    if normalize_postgres_url(database_url) == normalize_postgres_url(test_database_url):
        raise ValueError("TEST_DATABASE_URL must not match DATABASE_URL.")


class Settings(BaseSettings):
    """Application settings loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Event Ticket Booking System"
    ENVIRONMENT: str = "development"
    DEFAULT_CURRENCY: str = Field(default="INR", frozen=True)
    CORS_ORIGINS: str = "http://localhost:5173"

    DATABASE_URL: str = "postgresql+psycopg://USER:PASSWORD@HOST:6543/postgres?sslmode=require"
    TEST_DATABASE_URL: str = (
        "postgresql+psycopg://USER:PASSWORD@TEST_HOST:6543/postgres?sslmode=require"
    )
    DB_USE_NULL_POOL: bool = False

    JWT_SECRET_KEY: str = "dev-change-this-secret-key-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 120

    ADMIN_NAME: str = "Platform Admin"
    ADMIN_EMAIL: str = "admin@eventbook.in"
    ADMIN_PASSWORD: str = "ChangeMeAdmin!123"

    RAZORPAY_KEY_ID: str = "rzp_test_replace_me"
    RAZORPAY_KEY_SECRET: str = "replace_with_razorpay_test_secret"
    REQUIRE_RAZORPAY_FOR_BOOKING: bool = True

    @property
    def cors_origins_list(self) -> list[str]:
        origins = [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = os.getenv(env_key, "").strip()
            if host:
                origin = host if host.startswith("http") else f"https://{host}"
                if origin not in origins:
                    origins.append(origin)
        return origins

    @property
    def normalized_database_url(self) -> str:
        return normalize_postgres_url(self.DATABASE_URL)

    @property
    def normalized_test_database_url(self) -> str:
        return normalize_postgres_url(self.TEST_DATABASE_URL)


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
