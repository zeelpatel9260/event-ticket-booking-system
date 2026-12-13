import uuid
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.payment_gateway import PaymentGateway, RazorpayGateway

bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def get_payment_gateway() -> PaymentGateway:
    """Provide the configured Razorpay test-mode payment gateway."""
    return RazorpayGateway(
        key_id=settings.RAZORPAY_KEY_ID,
        key_secret=settings.RAZORPAY_KEY_SECRET,
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Authenticate Bearer JWT and return the active User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Authentication credentials were not provided.")

    payload = decode_access_token(credentials.credentials)
    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except ValueError as exc:
        raise UnauthorizedError("Invalid user identifier in token.") from exc

    user = UserRepository.get_by_id(db, user_id)
    if user is None:
        raise UnauthorizedError("User account not found or deactivated.")
    return user


def require_admin(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    """Ensure the authenticated user has admin privileges."""
    if current_user.role != "admin":
        raise ForbiddenError("Admin privileges are required for this action.")
    return current_user
