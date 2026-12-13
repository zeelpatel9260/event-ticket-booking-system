import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Data access methods for active (non-soft-deleted) users."""

    @staticmethod
    def get_by_id(db: Session, user_id: uuid.UUID) -> User | None:
        return db.scalar(
            select(User).where(User.id == user_id, User.deleted_at.is_(None))
        )

    @staticmethod
    def get_by_email(db: Session, email: str) -> User | None:
        normalized = email.strip().lower()
        return db.scalar(
            select(User).where(User.email == normalized, User.deleted_at.is_(None))
        )

    @staticmethod
    def create(
        db: Session,
        *,
        name: str,
        email: str,
        password_hash: str,
        role: str = "user",
    ) -> User:
        user = User(
            name=name,
            email=email.strip().lower(),
            password_hash=password_hash,
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
