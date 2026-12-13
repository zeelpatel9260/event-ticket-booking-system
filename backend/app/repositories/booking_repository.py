import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.booking import Booking


class BookingRepository:
    """Data access methods for bookings and booking line items."""

    @staticmethod
    def get_by_id(
        db: Session,
        booking_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> Booking | None:
        stmt = (
            select(Booking)
            .where(Booking.id == booking_id, Booking.deleted_at.is_(None))
            .options(
                selectinload(Booking.items),
                selectinload(Booking.event),
                selectinload(Booking.payment),
                selectinload(Booking.user),
            )
        )
        if for_update:
            stmt = stmt.with_for_update()
        return db.scalar(stmt)

    @staticmethod
    def list_for_user(db: Session, user_id: uuid.UUID) -> list[Booking]:
        stmt = (
            select(Booking)
            .where(Booking.user_id == user_id, Booking.deleted_at.is_(None))
            .options(
                selectinload(Booking.items),
                selectinload(Booking.event),
                selectinload(Booking.payment),
                selectinload(Booking.user),
            )
            .order_by(Booking.booked_at.desc())
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def list_all_for_event(db: Session, event_id: uuid.UUID) -> list[Booking]:
        stmt = (
            select(Booking)
            .where(Booking.event_id == event_id, Booking.deleted_at.is_(None))
            .options(
                selectinload(Booking.items),
                selectinload(Booking.event),
                selectinload(Booking.payment),
                selectinload(Booking.user),
            )
            .order_by(Booking.booked_at.desc())
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def list_confirmed_for_event(
        db: Session,
        event_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> list[Booking]:
        stmt = (
            select(Booking)
            .where(
                Booking.event_id == event_id,
                Booking.deleted_at.is_(None),
                Booking.status == "confirmed",
            )
            .options(
                selectinload(Booking.items),
                selectinload(Booking.payment),
            )
            .order_by(Booking.id.asc())
        )
        if for_update:
            stmt = stmt.with_for_update()
        return list(db.scalars(stmt).all())
