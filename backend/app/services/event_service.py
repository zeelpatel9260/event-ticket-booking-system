import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.event import Event, EventSection
from app.repositories.event_repository import EventRepository
from app.schemas.event import (
    AddSeatsRequest,
    EventCreate,
    EventSectionIn,
    EventUpdate,
    default_cancellation_policy,
)


def _sync_event_aggregates(event: Event, active_sections: list[EventSection]) -> None:
    """Keep parent event starting INR price and total seats synced with active sections."""
    event.ticket_price = min(sec.ticket_price for sec in active_sections)
    event.seats_available = sum(sec.seats_available for sec in active_sections)


def _ensure_future_datetime(dt: datetime) -> datetime:
    """Normalize naive datetimes to UTC and reject past event schedules."""
    normalized = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
    if normalized <= datetime.now(UTC):
        raise ValidationError("Event date and time must be in the future.")
    return normalized


class EventService:
    """Business logic for multi-section INR events."""

    @staticmethod
    def create_event(db: Session, payload: EventCreate) -> Event:
        event_dt = _ensure_future_datetime(payload.event_datetime)
        if EventRepository.get_by_event_code(db, payload.event_code) is not None:
            raise ConflictError(f"Event code '{payload.event_code}' already exists.")

        section_inputs: list[EventSectionIn]
        if payload.sections is not None:
            section_inputs = payload.sections
        else:
            assert payload.ticket_price is not None and payload.seats_available is not None
            section_inputs = [
                EventSectionIn(
                    name="General Admission",
                    ticket_price=payload.ticket_price,
                    seats_available=payload.seats_available,
                    sort_order=0,
                )
            ]

        policy_data = (
            payload.cancellation_policy.model_dump()
            if payload.cancellation_policy is not None
            else default_cancellation_policy()
        )

        event = Event(
            event_code=payload.event_code,
            name=payload.name,
            venue=payload.venue,
            category=payload.category.lower(),
            event_datetime=event_dt,
            currency="INR",
            ticket_price=min(s.ticket_price for s in section_inputs),
            seats_available=sum(s.seats_available for s in section_inputs),
            cancellation_policy=policy_data,
        )
        db.add(event)
        db.flush()

        for idx, sec in enumerate(section_inputs):
            db.add(
                EventSection(
                    event_id=event.id,
                    name=sec.name,
                    description=sec.description,
                    ticket_price=sec.ticket_price,
                    seats_available=sec.seats_available,
                    sort_order=(
                        sec.sort_order if "sort_order" in sec.model_fields_set else idx
                    ),
                )
            )

        db.commit()
        refreshed = EventRepository.get_by_id(db, event.id)
        assert refreshed is not None
        return refreshed

    @staticmethod
    def list_upcoming_events(db: Session) -> list[Event]:
        return EventRepository.list_upcoming(db, datetime.now(UTC))

    @staticmethod
    def search_events(
        db: Session,
        *,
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
        return EventRepository.search(
            db,
            now=datetime.now(UTC),
            name=name,
            venue=venue,
            category=category,
            start_date=start_date,
            end_date=end_date,
            min_price=min_price,
            max_price=max_price,
            include_past=include_past,
            include_deleted=include_deleted,
        )

    @staticmethod
    def update_event(db: Session, event_id: uuid.UUID, payload: EventUpdate) -> Event:
        event = EventRepository.get_by_id(db, event_id, for_update=True)
        if event is None:
            raise NotFoundError("Event not found.")

        if payload.event_code is not None and payload.event_code != event.event_code:
            existing = EventRepository.get_by_event_code(db, payload.event_code)
            if existing is not None and existing.id != event.id:
                raise ConflictError(f"Event code '{payload.event_code}' already exists.")
            event.event_code = payload.event_code

        if payload.name is not None:
            event.name = payload.name
        if payload.venue is not None:
            event.venue = payload.venue
        if payload.category is not None:
            event.category = payload.category.lower()
        if payload.event_datetime is not None:
            event.event_datetime = _ensure_future_datetime(payload.event_datetime)
        if payload.cancellation_policy is not None:
            event.cancellation_policy = payload.cancellation_policy.model_dump()

        active_sections = EventRepository.get_active_sections_for_event(
            db, event.id, for_update=True
        )
        if payload.sections is not None:
            active_sections = EventService._reconcile_sections(
                db, event, active_sections, payload.sections
            )
        elif payload.ticket_price is not None or payload.seats_available is not None:
            if len(active_sections) != 1:
                raise ValidationError(
                    "Provide 'sections' when updating pricing or seats for a multi-section event."
                )
            only_sec = active_sections[0]
            if payload.ticket_price is not None:
                only_sec.ticket_price = payload.ticket_price
            if payload.seats_available is not None:
                only_sec.seats_available = payload.seats_available

        _sync_event_aggregates(event, active_sections)
        db.commit()
        db.expire_all()
        refreshed = EventRepository.get_by_id(db, event.id)
        assert refreshed is not None
        return refreshed

    @staticmethod
    def _reconcile_sections(
        db: Session,
        event: Event,
        existing_sections: list[EventSection],
        incoming_sections: list[EventSectionIn],
    ) -> list[EventSection]:
        by_id = {sec.id: sec for sec in existing_sections}
        kept_ids: set[uuid.UUID] = set()
        resulting: list[EventSection] = []

        for idx, inc in enumerate(incoming_sections):
            if inc.id is not None and inc.id in by_id:
                sec = by_id[inc.id]
                sec.name = inc.name
                sec.description = inc.description
                sec.ticket_price = inc.ticket_price
                sec.seats_available = inc.seats_available
                sec.sort_order = inc.sort_order if "sort_order" in inc.model_fields_set else idx
                kept_ids.add(sec.id)
                resulting.append(sec)
            else:
                new_sec = EventSection(
                    event_id=event.id,
                    name=inc.name,
                    description=inc.description,
                    ticket_price=inc.ticket_price,
                    seats_available=inc.seats_available,
                    sort_order=inc.sort_order if "sort_order" in inc.model_fields_set else idx,
                )
                db.add(new_sec)
                resulting.append(new_sec)

        now = datetime.now(UTC)
        for sec in existing_sections:
            if sec.id not in kept_ids:
                if EventRepository.count_confirmed_bookings_for_section(db, sec.id) > 0:
                    raise ConflictError(
                        f"Cannot remove section '{sec.name}' because it has active bookings."
                    )
                sec.deleted_at = now

        db.flush()
        return resulting

    @staticmethod
    def add_seats(db: Session, event_id: uuid.UUID, payload: AddSeatsRequest) -> Event:
        event = EventRepository.get_by_id(db, event_id, for_update=True)
        if event is None:
            raise NotFoundError("Event not found.")

        active_sections = EventRepository.get_active_sections_for_event(
            db, event.id, for_update=True
        )
        if not active_sections:
            raise ValidationError("Event has no active seating sections.")

        target_section: EventSection | None = None
        if payload.section_id is None:
            if len(active_sections) == 1:
                target_section = active_sections[0]
            else:
                raise ValidationError(
                    "section_id is required when adding seats to a multi-section event."
                )
        else:
            target_section = next(
                (sec for sec in active_sections if sec.id == payload.section_id),
                None,
            )
            if target_section is None:
                raise NotFoundError("Seating section not found for this event.")

        target_section.seats_available += payload.seats
        _sync_event_aggregates(event, active_sections)
        db.commit()
        db.expire_all()
        refreshed = EventRepository.get_by_id(db, event.id)
        assert refreshed is not None
        return refreshed

    @staticmethod
    def soft_delete_event(db: Session, event_id: uuid.UUID) -> None:
        event = EventRepository.get_by_id(db, event_id, for_update=True)
        if event is None:
            raise NotFoundError("Event not found.")

        if EventRepository.count_confirmed_bookings_for_event(db, event.id) > 0:
            raise ConflictError(
                "Cannot delete event with active bookings. "
                "Please cancel all bookings for this event first."
            )

        now = datetime.now(UTC)
        active_sections = EventRepository.get_active_sections_for_event(
            db, event.id, for_update=True
        )
        for sec in active_sections:
            sec.deleted_at = now
        event.deleted_at = now
        db.commit()

    @staticmethod
    def set_booking_paused(db: Session, event_id: uuid.UUID, paused: bool) -> Event:
        event = EventRepository.get_by_id(db, event_id, for_update=True)
        if event is None:
            raise NotFoundError("Event not found.")
        event.is_booking_paused = paused
        db.commit()
        db.expire_all()
        refreshed = EventRepository.get_by_id(db, event.id)
        assert refreshed is not None
        return refreshed
