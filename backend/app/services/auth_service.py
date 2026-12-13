from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest


class AuthService:
    """Authentication business rules for registration and login."""

    @staticmethod
    def register(db: Session, payload: RegisterRequest) -> User:
        existing = UserRepository.get_by_email(db, payload.email)
        if existing is not None:
            raise ConflictError("An account with this email already exists.")

        return UserRepository.create(
            db,
            name=payload.name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            role="user",
        )

    @staticmethod
    def login(db: Session, payload: LoginRequest) -> tuple[str, User]:
        user = UserRepository.get_by_email(db, payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password.")

        token = create_access_token(subject=str(user.id), role=user.role)
        return token, user
