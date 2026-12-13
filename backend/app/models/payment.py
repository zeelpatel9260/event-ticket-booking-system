import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.booking import Booking
    from app.models.event import Event
    from app.models.user import User


class Payment(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("currency = 'INR'", name="ck_payments_currency_inr"),
        CheckConstraint("amount >= 0", name="ck_payments_amount_non_neg"),
        CheckConstraint("amount_paise >= 0", name="ck_payments_paise_non_neg"),
        CheckConstraint("refund_amount >= 0", name="ck_payments_refund_non_neg"),
        CheckConstraint(
            "status IN ('created', 'captured', 'failed', 'refund_initiated', 'refunded')",
            name="ck_payments_status",
        ),
        Index(
            "ix_payments_user_created",
            "user_id",
            "created_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=False,
    )
    gateway: Mapped[str] = mapped_column(
        String(30), nullable=False, default="razorpay", server_default="razorpay"
    )
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="INR", server_default="INR"
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    amount_paise: Mapped[int] = mapped_column(Integer, nullable=False)
    razorpay_order_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    razorpay_signature: Mapped[str | None] = mapped_column(String(255), nullable=True)
    razorpay_refund_id: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    items_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="created", server_default="created"
    )
    refund_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    policy_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped["User"] = relationship(back_populates="payments")
    event: Mapped["Event"] = relationship(back_populates="payments")
    booking: Mapped["Booking | None"] = relationship(back_populates="payment")
