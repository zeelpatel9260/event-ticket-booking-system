import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.payment import Payment


class PaymentRepository:
    """Data access methods for Razorpay INR payment records."""

    @staticmethod
    def get_by_order_id(
        db: Session,
        razorpay_order_id: str,
        *,
        for_update: bool = False,
    ) -> Payment | None:
        stmt = select(Payment).where(
            Payment.razorpay_order_id == razorpay_order_id,
            Payment.deleted_at.is_(None),
        )
        if for_update:
            stmt = stmt.with_for_update()
        return db.scalar(stmt)

    @staticmethod
    def get_by_payment_id(db: Session, razorpay_payment_id: str) -> Payment | None:
        return db.scalar(
            select(Payment).where(
                Payment.razorpay_payment_id == razorpay_payment_id,
                Payment.deleted_at.is_(None),
            )
        )

    @staticmethod
    def get_by_id(
        db: Session,
        payment_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Payment | None:
        stmt = select(Payment).where(Payment.id == payment_id, Payment.deleted_at.is_(None))
        if for_update:
            stmt = stmt.with_for_update()
        return db.scalar(stmt)

    @staticmethod
    def list_for_user(db: Session, user_id: uuid.UUID) -> list[Payment]:
        stmt = (
            select(Payment)
            .where(Payment.user_id == user_id, Payment.deleted_at.is_(None))
            .order_by(Payment.created_at.desc())
        )
        return list(db.scalars(stmt).all())
