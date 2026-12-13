import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_payment_gateway, require_admin
from app.core.exceptions import ForbiddenError
from app.db.session import get_db
from app.models.booking import Booking
from app.models.event import Event
from app.models.user import User
from app.schemas.booking import (
    AdminCancelBookingRequest,
    BookingOut,
    BookTicketsRequest,
    BulkCancelRequest,
    BulkCancelResponse,
    RefundPreviewOut,
)
from app.schemas.event import AddSeatsRequest, EventCreate, EventOut, EventUpdate
from app.services.booking_service import BookingService
from app.services.event_service import EventService
from app.services.payment_gateway import PaymentGateway

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("/search", response_model=list[EventOut])
def search_events(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    name: Annotated[str | None, Query()] = None,
    venue: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    start_date: Annotated[datetime | None, Query()] = None,
    end_date: Annotated[datetime | None, Query()] = None,
    min_price: Annotated[Decimal | None, Query(ge=Decimal("0"))] = None,
    max_price: Annotated[Decimal | None, Query(ge=Decimal("0"))] = None,
    include_past: Annotated[bool, Query()] = False,
    include_deleted: Annotated[bool, Query()] = False,
) -> list[Event]:
    if include_deleted and _current_user.role != "admin":
        raise ForbiddenError("Admin privileges are required to view deleted events.")
    return EventService.search_events(
        db,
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


@router.get("", response_model=list[EventOut])
def list_events(
    _current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Event]:
    return EventService.list_upcoming_events(db)


@router.post("", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> Event:
    return EventService.create_event(db, payload)


@router.put("/{event_id}", response_model=EventOut)
def update_event(
    event_id: uuid.UUID,
    payload: EventUpdate,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> Event:
    return EventService.update_event(db, event_id, payload)


@router.post("/{event_id}/add-seats", response_model=EventOut)
def add_seats(
    event_id: uuid.UUID,
    payload: AddSeatsRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> Event:
    return EventService.add_seats(db, event_id, payload)


@router.post("/{event_id}/book", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def book_event(
    event_id: uuid.UUID,
    payload: BookTicketsRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
) -> Booking:
    return BookingService.book_event(db, current_user, event_id, payload, gateway)


@router.post("/{event_id}/cancel-all-bookings", response_model=BulkCancelResponse)
def cancel_all_bookings(
    event_id: uuid.UUID,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
    payload: Annotated[BulkCancelRequest | None, Body()] = None,
) -> BulkCancelResponse:
    reason = payload.reason if payload and payload.reason else "event_cancelled_by_admin"
    return BookingService.cancel_all_bookings_for_event(db, event_id, reason, gateway)


@router.get("/{event_id}/bookings", response_model=list[BookingOut])
def list_event_bookings(
    event_id: uuid.UUID,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Booking]:
    return BookingService.list_event_bookings_for_admin(db, event_id)


@router.get(
    "/{event_id}/bookings/{booking_id}/refund-preview",
    response_model=RefundPreviewOut,
)
def preview_event_booking_refund(
    event_id: uuid.UUID,
    booking_id: uuid.UUID,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    refund_mode: Annotated[Literal["policy", "full"], Query()] = "policy",
    requested_at: Annotated[datetime | None, Query()] = None,
) -> RefundPreviewOut:
    return BookingService.preview_refund(
        db,
        booking_id=booking_id,
        event_id=event_id,
        refund_mode=refund_mode,
        requested_at=requested_at,
    )


@router.post(
    "/{event_id}/bookings/{booking_id}/cancel-refund",
    response_model=BookingOut,
)
def admin_cancel_event_booking_refund(
    event_id: uuid.UUID,
    booking_id: uuid.UUID,
    payload: AdminCancelBookingRequest,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
) -> Booking:
    return BookingService.admin_cancel_booking_with_refund(
        db,
        event_id=event_id,
        booking_id=booking_id,
        payload=payload,
        gateway=gateway,
    )


@router.post("/{event_id}/pause-booking", response_model=EventOut)
def pause_booking(
    event_id: uuid.UUID,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> Event:
    return EventService.set_booking_paused(db, event_id, paused=True)


@router.post("/{event_id}/resume-booking", response_model=EventOut)
def resume_booking(
    event_id: uuid.UUID,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> Event:
    return EventService.set_booking_paused(db, event_id, paused=False)


@router.delete("/{event_id}")
def delete_event(
    event_id: uuid.UUID,
    _admin: Annotated[User, Depends(require_admin)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, str]:
    EventService.soft_delete_event(db, event_id)
    return {"message": "Event deleted", "id": str(event_id)}
