import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, selectinload

from app.models.booking import Booking, BookingItem
from app.models.event import Event, EventSection


class EventRepository:
    """Data access methods for active events and seating sections."""

    @staticmethod
    def get_by_id(
        db: Session,
        event_id: uuid.UUID,
        *,
        for_update: bool = False,
        include_deleted: bool = False,
    ) -> Event | None:
        stmt = select(Event).where(Event.id == event_id).options(selectinload(Event.sections))
        if not include_deleted:
            stmt = stmt.where(Event.deleted_at.is_(None))
        if for_update:
            stmt = stmt.with_for_update()
        return db.scalar(stmt)

    @staticmethod
    def get_by_event_code(db: Session, event_code: str) -> Event | None:
        return db.scalar(select(Event).where(Event.event_code == event_code))

    @staticmethod
    def list_upcoming(db: Session, now: datetime) -> list[Event]:
        stmt = (
            select(Event)
            .where(Event.deleted_at.is_(None), Event.event_datetime > now)
            .options(selectinload(Event.sections))
            .order_by(Event.event_datetime.asc())
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def search(
        db: Session,
        *,
        now: datetime,
        name: str | None = None,
        venue: str | None = None,
        category: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        min_price: Decimal | None = None,
        max_price: Decimal | None = None,
        include_past: bool = False,
        include_deleted: bool = False,
    ) -> list[Event]:
        stmt = select(Event).options(selectinload(Event.sections))
        if not include_deleted:
            stmt = stmt.where(Event.deleted_at.is_(None))

        if not include_past:
            stmt = stmt.where(Event.event_datetime > now)
        if name:
            stmt = stmt.where(Event.name.ilike(f"%{name.strip()}%"))
        if venue:
            stmt = stmt.where(Event.venue.ilike(f"%{venue.strip()}%"))
        if category:
            stmt = stmt.where(func.lower(Event.category) == category.strip().lower())
        if start_date is not None:
            stmt = stmt.where(Event.event_datetime >= start_date)
        if end_date is not None:
            stmt = stmt.where(Event.event_datetime <= end_date)
        if min_price is not None or max_price is not None:
            section_filters = [EventSection.deleted_at.is_(None)]
            if min_price is not None:
                section_filters.append(EventSection.ticket_price >= min_price)
            if max_price is not None:
                section_filters.append(EventSection.ticket_price <= max_price)
            stmt = stmt.where(Event.sections.any(and_(*section_filters)))

        stmt = stmt.order_by(Event.event_datetime.asc())
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_active_sections_for_event(
        db: Session,
        event_id: uuid.UUID,
        *,
        for_update: bool = False,
    ) -> list[EventSection]:
        stmt = select(EventSection).where(
            EventSection.event_id == event_id,
            EventSection.deleted_at.is_(None),
        )
        # Lock rows in deterministic UUID order to avoid multi-section deadlocks.
        stmt = stmt.order_by(EventSection.id.asc() if for_update else EventSection.sort_order.asc())
        if for_update:
            stmt = stmt.with_for_update()
        return list(db.scalars(stmt).all())

    @staticmethod
    def count_confirmed_bookings_for_section(db: Session, section_id: uuid.UUID) -> int:
        stmt = (
            select(func.count(BookingItem.id))
            .join(Booking, Booking.id == BookingItem.booking_id)
            .where(
                BookingItem.section_id == section_id,
                BookingItem.deleted_at.is_(None),
                Booking.deleted_at.is_(None),
                Booking.status == "confirmed",
            )
        )
        return int(db.scalar(stmt) or 0)

    @staticmethod
    def count_confirmed_bookings_for_event(db: Session, event_id: uuid.UUID) -> int:
        stmt = select(func.count(Booking.id)).where(
            Booking.event_id == event_id,
            Booking.deleted_at.is_(None),
            Booking.status == "confirmed",
        )
        return int(db.scalar(stmt) or 0)
