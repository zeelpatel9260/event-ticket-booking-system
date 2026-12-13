import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_payment_gateway
from app.db.session import get_db
from app.models.booking import Booking
from app.models.user import User
from app.schemas.booking import BookingOut, RefundPreviewOut
from app.services.booking_service import BookingService
from app.services.payment_gateway import PaymentGateway

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


@router.get("/me", response_model=list[BookingOut])
def list_my_bookings(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Booking]:
    return BookingService.list_my_bookings(db, current_user)


@router.get("/{booking_id}/refund-preview", response_model=RefundPreviewOut)
def preview_my_booking_refund(
    booking_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RefundPreviewOut:
    return BookingService.preview_refund(
        db,
        booking_id=booking_id,
        actor_user=current_user,
        refund_mode="policy",
    )


@router.post("/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking(
    booking_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
) -> Booking:
    return BookingService.cancel_booking(db, current_user, booking_id, gateway)
