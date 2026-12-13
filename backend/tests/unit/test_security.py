from datetime import timedelta

import pytest

from app.core.exceptions import UnauthorizedError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_verification():
    raw = "StrongPass@123"
    hashed = hash_password(raw)

    assert hashed != raw
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPass@123", hashed) is False


def test_jwt_create_and_decode_round_trip():
    token = create_access_token(subject="user-123", role="admin")
    payload = decode_access_token(token)

    assert payload["sub"] == "user-123"
    assert payload["role"] == "admin"


def test_jwt_rejects_expired_and_tampered_tokens():
    expired = create_access_token(
        subject="user-123",
        role="user",
        expires_delta=timedelta(minutes=-1),
    )
    with pytest.raises(UnauthorizedError):
        decode_access_token(expired)

    with pytest.raises(UnauthorizedError):
        decode_access_token("not.a.valid.jwt")
