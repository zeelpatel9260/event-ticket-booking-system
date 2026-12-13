import pytest

from app.core.config import Settings, normalize_postgres_url, validate_test_database_isolation


def test_normalize_postgres_url_converts_legacy_schemes():
    assert (
        normalize_postgres_url("postgres://user:pass@host:6543/postgres?sslmode=require")
        == "postgresql+psycopg://user:pass@host:6543/postgres?sslmode=require"
    )
    assert (
        normalize_postgres_url("postgresql://user:pass@host:6543/postgres")
        == "postgresql+psycopg://user:pass@host:6543/postgres"
    )
    assert (
        normalize_postgres_url("postgresql+psycopg://user:pass@host:6543/postgres")
        == "postgresql+psycopg://user:pass@host:6543/postgres"
    )


def test_settings_parses_cors_origins_and_enforces_inr():
    settings = Settings(
        DATABASE_URL="postgresql://u:p@dev:6543/postgres",
        TEST_DATABASE_URL="postgresql://u:p@test:6543/postgres",
        CORS_ORIGINS="http://localhost:5173, https://tickets.example.in",
        JWT_SECRET_KEY="super-secret-test-key-at-least-32-chars",
    )
    assert settings.cors_origins_list == [
        "http://localhost:5173",
        "https://tickets.example.in",
    ]
    assert settings.DEFAULT_CURRENCY == "INR"
    assert settings.normalized_database_url.startswith("postgresql+psycopg://")
    assert settings.normalized_test_database_url.startswith("postgresql+psycopg://")


def test_settings_appends_vercel_origins_when_present(monkeypatch):
    monkeypatch.setenv("VERCEL_URL", "event-app-preview.vercel.app")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "event-app.vercel.app")
    settings = Settings(
        DATABASE_URL="postgresql://u:p@dev:6543/postgres",
        TEST_DATABASE_URL="postgresql://u:p@test:6543/postgres",
        CORS_ORIGINS="http://localhost:5173",
        JWT_SECRET_KEY="super-secret-test-key-at-least-32-chars",
    )
    assert "https://event-app-preview.vercel.app" in settings.cors_origins_list
    assert "https://event-app.vercel.app" in settings.cors_origins_list


def test_validate_test_database_isolation_rejects_same_url():
    with pytest.raises(ValueError, match="must not match"):
        validate_test_database_isolation(
            "postgresql+psycopg://u:p@same:6543/postgres",
            "postgresql://u:p@same:6543/postgres",
        )


def test_validate_test_database_isolation_rejects_placeholder_url():
    with pytest.raises(ValueError, match="placeholder|configured"):
        validate_test_database_isolation(
            "postgresql+psycopg://u:p@dev:6543/postgres",
            "postgresql+psycopg://USER:PASSWORD@TEST_HOST:6543/postgres?sslmode=require",
        )
