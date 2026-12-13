from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.seed import seed_default_admin


def register_and_login_user(
    client: TestClient,
    *,
    name: str = "Test User",
    email: str = "user@example.in",
    password: str = "StrongPassword@123",
) -> tuple[dict, dict[str, str]]:
    reg = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return login.json()["user"], {"Authorization": f"Bearer {token}"}


def login_seeded_admin(client: TestClient, db_session: Session) -> tuple[dict, dict[str, str]]:
    admin = seed_default_admin(db_session)
    login = client.post(
        "/api/auth/login",
        json={"email": admin.email, "password": settings.ADMIN_PASSWORD},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return login.json()["user"], {"Authorization": f"Bearer {token}"}


def future_iso(days: int = 7, hours: int = 0) -> str:
    return (datetime.now(UTC) + timedelta(days=days, hours=hours)).isoformat()


def past_iso(days: int = 2) -> str:
    return (datetime.now(UTC) - timedelta(days=days)).isoformat()
