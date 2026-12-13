from datetime import UTC, datetime

import pytest

from app.api.deps import require_admin
from app.core.exceptions import ForbiddenError
from app.db.seed import seed_default_admin
from app.models.user import User


@pytest.mark.integration
def test_register_user_succeeds_and_forbids_role(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "name": "Priya Nair",
            "email": "Priya.Nair@Example.IN",
            "password": "StrongPassword@123",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "priya.nair@example.in"
    assert data["name"] == "Priya Nair"
    assert data["role"] == "user"
    assert "password_hash" not in data

    admin_attempt = client.post(
        "/api/auth/register",
        json={
            "name": "Sneaky User",
            "email": "sneaky@example.in",
            "password": "StrongPassword@123",
            "role": "admin",
        },
    )
    assert admin_attempt.status_code == 422


@pytest.mark.integration
def test_register_duplicate_email_returns_409(client):
    payload = {
        "name": "Rohan Verma",
        "email": "rohan@example.in",
        "password": "StrongPassword@123",
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post(
        "/api/auth/register",
        json={**payload, "email": "ROHAN@example.in"},
    )
    assert second.status_code == 409


@pytest.mark.integration
def test_login_succeeds_for_user_and_seeded_admin(client, db_session):
    client.post(
        "/api/auth/register",
        json={
            "name": "Ananya Iyer",
            "email": "ananya@example.in",
            "password": "StrongPassword@123",
        },
    )

    user_login = client.post(
        "/api/auth/login",
        json={"email": "ANANYA@example.in", "password": "StrongPassword@123"},
    )
    assert user_login.status_code == 200
    body = user_login.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["role"] == "user"

    admin = seed_default_admin(db_session)
    from app.core.config import settings

    admin_login = client.post(
        "/api/auth/login",
        json={"email": admin.email, "password": settings.ADMIN_PASSWORD},
    )
    assert admin_login.status_code == 200
    assert admin_login.json()["user"]["role"] == "admin"


@pytest.mark.integration
def test_login_rejects_invalid_credentials_and_soft_deleted_users(client, db_session):
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Kabir Das",
            "email": "kabir@example.in",
            "password": "StrongPassword@123",
        },
    )
    assert reg.status_code == 201

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "kabir@example.in", "password": "WrongPassword!"},
    )
    assert wrong_pw.status_code == 401

    unknown = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.in", "password": "StrongPassword@123"},
    )
    assert unknown.status_code == 401

    user = db_session.get(User, reg.json()["id"])
    assert user is not None
    user.deleted_at = datetime.now(UTC)
    db_session.commit()

    deleted_login = client.post(
        "/api/auth/login",
        json={"email": "kabir@example.in", "password": "StrongPassword@123"},
    )
    assert deleted_login.status_code == 401


@pytest.mark.integration
def test_auth_me_and_require_admin_dependency(client, db_session):
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.get("/api/auth/me", headers={"Authorization": "Bearer bad.token"}).status_code
        == 401
    )

    client.post(
        "/api/auth/register",
        json={
            "name": "Meera Joshi",
            "email": "meera@example.in",
            "password": "StrongPassword@123",
        },
    )
    login = client.post(
        "/api/auth/login",
        json={"email": "meera@example.in", "password": "StrongPassword@123"},
    )
    token = login.json()["access_token"]

    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "meera@example.in"

    regular_user = db_session.get(User, me_resp.json()["id"])
    assert regular_user is not None
    with pytest.raises(ForbiddenError):
        require_admin(regular_user)

    admin_user = seed_default_admin(db_session)
    assert require_admin(admin_user).id == admin_user.id
