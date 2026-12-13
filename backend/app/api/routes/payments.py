from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_payment_gateway
from app.db.session import get_db
from app.models.booking import Booking
from app.models.payment import Payment
from app.models.user import User
from app.schemas.booking import BookingOut
from app.schemas.payment import (
    CreateOrderRequest,
    CreateOrderResponse,
    PaymentOut,
    VerifyPaymentAndBookRequest,
)
from app.services.booking_service import BookingService
from app.services.payment_gateway import PaymentGateway

router = APIRouter(prefix="/api/payments", tags=["payments"])


@router.post(
    "/create-order",
    response_model=CreateOrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order(
    payload: CreateOrderRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
) -> CreateOrderResponse:
    return BookingService.create_razorpay_order(db, current_user, payload, gateway)


@router.post("/verify-and-book", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def verify_and_book(
    payload: VerifyPaymentAndBookRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    gateway: Annotated[PaymentGateway, Depends(get_payment_gateway)],
) -> Booking:
    return BookingService.verify_and_book(db, current_user, payload, gateway)


@router.get("/me", response_model=list[PaymentOut])
def list_my_payments(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[Payment]:
    return BookingService.list_my_payments(db, current_user)
