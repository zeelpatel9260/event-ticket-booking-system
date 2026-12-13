from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User


def seed_default_admin(db: Session) -> User:
    """Idempotently create or return the default platform admin user."""
    admin_email = settings.ADMIN_EMAIL.strip().lower()
    existing = db.scalar(
        select(User).where(User.email == admin_email, User.deleted_at.is_(None))
    )
    if existing is not None:
        if existing.role != "admin":
            existing.role = "admin"
            db.commit()
            db.refresh(existing)
        return existing

    admin = User(
        name=settings.ADMIN_NAME.strip(),
        email=admin_email,
        password_hash=hash_password(settings.ADMIN_PASSWORD),
        role="admin",
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin


def main() -> None:
    with SessionLocal() as db:
        admin = seed_default_admin(db)
        print(f"Seeded admin user: {admin.email} (id={admin.id})")


if __name__ == "__main__":
    main()
