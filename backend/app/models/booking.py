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

from app.db.base import Base, SoftDeleteMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.event import Event, EventSection
    from app.models.payment import Payment
    from app.models.user import User


class Booking(UUIDPrimaryKeyMixin, SoftDeleteMixin, Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("tickets >= 1", name="ck_bookings_tickets_min_1"),
        CheckConstraint("currency = 'INR'", name="ck_bookings_currency_inr"),
        CheckConstraint("total_price >= 0", name="ck_bookings_total_non_neg"),
        CheckConstraint("status IN ('confirmed', 'cancelled')", name="ck_bookings_status"),
        CheckConstraint(
            "refund_status IN ('none', 'initiated', 'completed', 'failed')",
            name="ck_bookings_refund_status",
        ),
        CheckConstraint("refund_amount >= 0", name="ck_bookings_refund_non_neg"),
        Index(
            "ix_bookings_user_booked_at",
            "user_id",
            "booked_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_bookings_event_status",
            "event_id",
            "status",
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
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("payments.id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
    )
    tickets: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="INR", server_default="INR"
    )
    total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="confirmed", server_default="confirmed"
    )
    booked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    refund_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="none", server_default="none"
    )
    refund_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    refund_initiated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancellation_policy_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True
    )
    policy_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped["User"] = relationship(back_populates="bookings")
    event: Mapped["Event"] = relationship(back_populates="bookings")
    payment: Mapped["Payment | None"] = relationship(back_populates="booking")
    items: Mapped[list["BookingItem"]] = relationship(back_populates="booking")


class BookingItem(UUIDPrimaryKeyMixin, SoftDeleteMixin, Base):
    __tablename__ = "booking_items"
    __table_args__ = (
        CheckConstraint("unit_price_snapshot >= 0", name="ck_booking_items_unit_price_non_neg"),
        CheckConstraint("tickets >= 1", name="ck_booking_items_tickets_min_1"),
        CheckConstraint("subtotal_price >= 0", name="ck_booking_items_subtotal_non_neg"),
        Index(
            "ix_booking_items_booking_id",
            "booking_id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_booking_items_section_id",
            "section_id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("bookings.id", ondelete="RESTRICT"),
        nullable=False,
    )
    section_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("event_sections.id", ondelete="RESTRICT"),
        nullable=False,
    )
    section_name_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    tickets: Mapped[int] = mapped_column(Integer, nullable=False)
    subtotal_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    booking: Mapped["Booking"] = relationship(back_populates="items")
    section: Mapped["EventSection"] = relationship(back_populates="booking_items")
