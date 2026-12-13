import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.db.session import get_db
from app.models.event import Event
from app.models.user import User
from app.schemas.event import AddSeatsRequest, EventCreate, EventOut, EventUpdate
from app.services.event_service import EventService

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
) -> list[Event]:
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
