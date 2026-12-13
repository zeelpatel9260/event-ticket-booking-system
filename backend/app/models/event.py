import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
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
    from app.models.booking import Booking, BookingItem
    from app.models.payment import Payment


class Event(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("currency = 'INR'", name="ck_events_currency_inr"),
        CheckConstraint("ticket_price >= 0", name="ck_events_ticket_price_non_neg"),
        CheckConstraint("seats_available >= 0", name="ck_events_seats_non_neg"),
        Index(
            "ix_events_active_datetime",
            "event_datetime",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_events_active_category",
            "category",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_events_active_price",
            "ticket_price",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    event_code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    venue: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    event_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default="INR", server_default="INR"
    )
    ticket_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    seats_available: Mapped[int] = mapped_column(Integer, nullable=False)
    is_booking_paused: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    cancellation_policy: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: {
            "no_refund": False,
            "rules": [{"hours_before": 0, "refund_percentage": 100}],
        },
        server_default=text(
            '\'{"no_refund": false, "rules": '
            '[{"hours_before": 0, "refund_percentage": 100}]}\'::jsonb'
        ),
    )

    sections: Mapped[list["EventSection"]] = relationship(
        back_populates="event",
        primaryjoin="and_(Event.id == EventSection.event_id, EventSection.deleted_at.is_(None))",
        order_by="EventSection.sort_order",
    )
    bookings: Mapped[list["Booking"]] = relationship(back_populates="event")
    payments: Mapped[list["Payment"]] = relationship(back_populates="event")


class EventSection(UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "event_sections"
    __table_args__ = (
        CheckConstraint("ticket_price >= 0", name="ck_event_sections_price_non_neg"),
        CheckConstraint("seats_available >= 0", name="ck_event_sections_seats_non_neg"),
        Index(
            "uq_event_sections_active_name",
            "event_id",
            "name",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_event_sections_event_price",
            "event_id",
            "ticket_price",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    ticket_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    seats_available: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")

    event: Mapped["Event"] = relationship(back_populates="sections")
    booking_items: Mapped[list["BookingItem"]] = relationship(back_populates="section")
