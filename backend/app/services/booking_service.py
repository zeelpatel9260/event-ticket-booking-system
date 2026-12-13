import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    PaymentRequiredError,
    ValidationError,
)
from app.models.booking import Booking, BookingItem
from app.models.event import Event, EventSection
from app.models.payment import Payment
from app.models.user import User
from app.repositories.booking_repository import BookingRepository
from app.repositories.event_repository import EventRepository
from app.repositories.payment_repository import PaymentRepository
from app.schemas.booking import BookingItemRequest, BookTicketsRequest, BulkCancelResponse
from app.schemas.payment import (
    CreateOrderRequest,
    CreateOrderResponse,
    VerifyPaymentAndBookRequest,
)
from app.services.payment_gateway import PaymentGateway, to_paise


def _resolve_requested_items(
    sections: list[EventSection],
    *,
    tickets: int | None,
    section_id: uuid.UUID | None,
    items: list[BookingItemRequest] | None,
) -> list[tuple[EventSection, int]]:
    """Map single or multi-section booking inputs to sorted (EventSection, qty) pairs."""
    if not sections:
        raise ValidationError("Event has no active seating sections.")

    by_id = {sec.id: sec for sec in sections}
    resolved: list[tuple[EventSection, int]] = []

    if items is not None:
        for entry in items:
            sec = by_id.get(entry.section_id)
            if sec is None:
                raise NotFoundError(f"Seating section '{entry.section_id}' not found.")
            resolved.append((sec, entry.tickets))
    else:
        assert tickets is not None
        if section_id is not None:
            sec = by_id.get(section_id)
            if sec is None:
                raise NotFoundError(f"Seating section '{section_id}' not found.")
            resolved.append((sec, tickets))
        elif len(sections) == 1:
            resolved.append((sections[0], tickets))
        else:
            raise ValidationError(
                "section_id or items is required when booking a multi-section event."
            )

    resolved.sort(key=lambda pair: str(pair[0].id))
    return resolved


def _ensure_upcoming_and_seats(
    event: Event,
    resolved_items: list[tuple[EventSection, int]],
    now: datetime,
) -> None:
    if event.event_datetime <= now:
        raise ValidationError("Cannot book tickets for an event that has already started.")
    for sec, qty in resolved_items:
        if qty < 1:
            raise ValidationError("Ticket count must be at least 1.")
        if sec.seats_available < qty:
            raise ConflictError(
                f"Not enough seats available in '{sec.name}' "
                f"(requested {qty}, available {sec.seats_available})."
            )


def _apply_cancellation_and_refund(
    *,
    booking: Booking,
    event: Event,
    sections_by_id: dict[uuid.UUID, EventSection],
    payment: Payment | None,
    reason: str,
    gateway: PaymentGateway,
    now: datetime,
) -> None:
    """Restore seats, mark booking cancelled, and trigger Razorpay refund if paid."""
    for item in booking.items:
        sec = sections_by_id.get(item.section_id)
        if sec is not None:
            sec.seats_available += item.tickets

    event.seats_available = sum(sec.seats_available for sec in sections_by_id.values())

    if payment is not None and payment.razorpay_payment_id:
        refund_paise = to_paise(booking.total_price)
        refund_resp = gateway.refund_payment(
            payment_id=payment.razorpay_payment_id,
            amount_paise=refund_paise,
            notes={"booking_id": str(booking.id), "reason": reason},
        )
        payment.razorpay_refund_id = refund_resp.get("id")
        payment.refund_amount = booking.total_price
        payment.refunded_at = now
        payment.status = (
            "refunded" if refund_resp.get("status") == "processed" else "refund_initiated"
        )

    booking.status = "cancelled"
    booking.cancelled_at = now
    booking.cancellation_reason = reason
    booking.refund_status = "initiated"
    booking.refund_amount = booking.total_price
    booking.refund_initiated_at = now


class BookingService:
    """Business logic for Razorpay INR orders, multi-section bookings, and refunds."""

    @staticmethod
    def create_razorpay_order(
        db: Session,
        user: User,
        payload: CreateOrderRequest,
        gateway: PaymentGateway,
    ) -> CreateOrderResponse:
        event = EventRepository.get_by_id(db, payload.event_id)
        if event is None:
            raise NotFoundError("Event not found.")

        sections = EventRepository.get_active_sections_for_event(db, event.id)
        resolved = _resolve_requested_items(
            sections,
            tickets=payload.tickets,
            section_id=payload.section_id,
            items=payload.items,
        )
        _ensure_upcoming_and_seats(event, resolved, datetime.now(UTC))

        total_amount = sum(
            (sec.ticket_price * qty for sec, qty in resolved),
            start=Decimal("0.00"),
        )
        amount_paise = to_paise(total_amount)
        receipt = f"evt_{str(event.id).replace('-', '')[:12]}_{uuid.uuid4().hex[:8]}"
        rzp_order = gateway.create_order(
            amount_paise=amount_paise,
            currency="INR",
            receipt=receipt,
        )

        snapshot = [
            {
                "section_id": str(sec.id),
                "section_name": sec.name,
                "tickets": qty,
                "unit_price": str(sec.ticket_price),
            }
            for sec, qty in resolved
        ]
        payment = Payment(
            user_id=user.id,
            event_id=event.id,
            gateway="razorpay",
            currency="INR",
            amount=total_amount,
            amount_paise=amount_paise,
            razorpay_order_id=rzp_order["id"],
            items_snapshot=snapshot,
            status="created",
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)

        return CreateOrderResponse(
            payment_id=payment.id,
            razorpay_order_id=payment.razorpay_order_id,
            razorpay_key_id=gateway.key_id,
            amount=total_amount,
            amount_paise=amount_paise,
            currency="INR",
            event_id=event.id,
            event_name=event.name,
            items=snapshot,
        )

    @staticmethod
    def verify_and_book(
        db: Session,
        user: User,
        payload: VerifyPaymentAndBookRequest,
        gateway: PaymentGateway,
        *,
        expected_event_id: uuid.UUID | None = None,
    ) -> Booking:
        payment = PaymentRepository.get_by_order_id(
            db, payload.razorpay_order_id, for_update=True
        )
        if payment is None:
            raise NotFoundError("Payment order not found.")
        if payment.user_id != user.id:
            raise ForbiddenError("You are not authorized to complete this payment order.")
        if expected_event_id is not None and payment.event_id != expected_event_id:
            raise ValidationError("Payment order does not match the target event.")
        if payment.status != "created":
            raise ConflictError("This payment order has already been processed.")

        existing_pay = PaymentRepository.get_by_payment_id(db, payload.razorpay_payment_id)
        if existing_pay is not None:
            raise ConflictError("Razorpay payment ID has already been used.")

        gateway.verify_signature(
            order_id=payload.razorpay_order_id,
            payment_id=payload.razorpay_payment_id,
            signature=payload.razorpay_signature,
        )

        requested_items = [
            BookingItemRequest(
                section_id=uuid.UUID(item["section_id"]),
                tickets=int(item["tickets"]),
            )
            for item in payment.items_snapshot
        ]

        booking = BookingService._confirm_booking(
            db=db,
            user=user,
            event_id=payment.event_id,
            tickets=None,
            section_id=None,
            items=requested_items,
            payment=payment,
            razorpay_payment_id=payload.razorpay_payment_id,
            razorpay_signature=payload.razorpay_signature,
        )
        return booking

    @staticmethod
    def book_event(
        db: Session,
        user: User,
        event_id: uuid.UUID,
        payload: BookTicketsRequest,
        gateway: PaymentGateway,
    ) -> Booking:
        proof_fields = (
            payload.razorpay_order_id,
            payload.razorpay_payment_id,
            payload.razorpay_signature,
        )
        if any(field is not None for field in proof_fields):
            if not all(field is not None for field in proof_fields):
                raise ValidationError(
                    "Provide razorpay_order_id, razorpay_payment_id, and razorpay_signature."
                )
            assert (
                payload.razorpay_order_id is not None
                and payload.razorpay_payment_id is not None
                and payload.razorpay_signature is not None
            )
            return BookingService.verify_and_book(
                db=db,
                user=user,
                payload=VerifyPaymentAndBookRequest(
                    razorpay_order_id=payload.razorpay_order_id,
                    razorpay_payment_id=payload.razorpay_payment_id,
                    razorpay_signature=payload.razorpay_signature,
                ),
                gateway=gateway,
                expected_event_id=event_id,
            )

        if settings.REQUIRE_RAZORPAY_FOR_BOOKING:
            raise PaymentRequiredError(
                "Payment required. Create a Razorpay order and complete checkout first."
            )

        return BookingService._confirm_booking(
            db=db,
            user=user,
            event_id=event_id,
            tickets=payload.tickets,
            section_id=payload.section_id,
            items=payload.items,
        )

    @staticmethod
    def _confirm_booking(
        *,
        db: Session,
        user: User,
        event_id: uuid.UUID,
        tickets: int | None,
        section_id: uuid.UUID | None,
        items: list[BookingItemRequest] | None,
        payment: Payment | None = None,
        razorpay_payment_id: str | None = None,
        razorpay_signature: str | None = None,
    ) -> Booking:
        event = EventRepository.get_by_id(db, event_id, for_update=True)
        if event is None:
            raise NotFoundError("Event not found.")

        sections = EventRepository.get_active_sections_for_event(db, event.id, for_update=True)
        resolved = _resolve_requested_items(
            sections,
            tickets=tickets,
            section_id=section_id,
            items=items,
        )
        _ensure_upcoming_and_seats(event, resolved, datetime.now(UTC))

        total_tickets = sum(qty for _, qty in resolved)
        total_price = sum(
            (sec.ticket_price * qty for sec, qty in resolved),
            start=Decimal("0.00"),
        )

        for sec, qty in resolved:
            sec.seats_available -= qty
        event.seats_available = sum(sec.seats_available for sec in sections)

        if payment is not None:
            payment.razorpay_payment_id = razorpay_payment_id
            payment.razorpay_signature = razorpay_signature
            payment.status = "captured"

        booking = Booking(
            user_id=user.id,
            event_id=event.id,
            payment_id=payment.id if payment is not None else None,
            tickets=total_tickets,
            currency="INR",
            total_price=total_price,
            status="confirmed",
            refund_status="none",
            refund_amount=Decimal("0.00"),
        )
        db.add(booking)
        db.flush()

        for sec, qty in resolved:
            db.add(
                BookingItem(
                    booking_id=booking.id,
                    section_id=sec.id,
                    section_name_snapshot=sec.name,
                    unit_price_snapshot=sec.ticket_price,
                    tickets=qty,
                    subtotal_price=sec.ticket_price * qty,
                )
            )

        db.commit()
        db.expire_all()
        created = BookingRepository.get_by_id(db, booking.id)
        assert created is not None
        return created

    @staticmethod
    def list_my_bookings(db: Session, user: User) -> list[Booking]:
        return BookingRepository.list_for_user(db, user.id)

    @staticmethod
    def list_my_payments(db: Session, user: User) -> list[Payment]:
        return PaymentRepository.list_for_user(db, user.id)

    @staticmethod
    def cancel_booking(
        db: Session,
        user: User,
        booking_id: uuid.UUID,
        gateway: PaymentGateway,
    ) -> Booking:
        booking = BookingRepository.get_by_id(db, booking_id, for_update=True)
        if booking is None:
            raise NotFoundError("Booking not found.")
        if booking.user_id != user.id:
            raise ForbiddenError("You can only cancel your own bookings.")
        if booking.status == "cancelled":
            raise ConflictError("This booking has already been cancelled.")

        event = EventRepository.get_by_id(db, booking.event_id, for_update=True)
        if event is None:
            raise NotFoundError("Associated event not found.")

        now = datetime.now(UTC)
        if event.event_datetime <= now:
            raise ValidationError("Cannot cancel a booking after the event has started.")

        sections = EventRepository.get_active_sections_for_event(db, event.id, for_update=True)
        sections_by_id = {sec.id: sec for sec in sections}
        payment = (
            PaymentRepository.get_by_id(db, booking.payment_id, for_update=True)
            if booking.payment_id is not None
            else None
        )

        _apply_cancellation_and_refund(
            booking=booking,
            event=event,
            sections_by_id=sections_by_id,
            payment=payment,
            reason="cancelled_by_user",
            gateway=gateway,
            now=now,
        )

        db.commit()
        db.expire_all()
        refreshed = BookingRepository.get_by_id(db, booking.id)
        assert refreshed is not None
        return refreshed

    @staticmethod
    def cancel_all_bookings_for_event(
        db: Session,
        event_id: uuid.UUID,
        reason: str,
        gateway: PaymentGateway,
    ) -> BulkCancelResponse:
        event = EventRepository.get_by_id(db, event_id, for_update=True)
        if event is None:
            raise NotFoundError("Event not found.")

        sections = EventRepository.get_active_sections_for_event(db, event.id, for_update=True)
        sections_by_id = {sec.id: sec for sec in sections}
        confirmed = BookingRepository.list_confirmed_for_event(db, event.id, for_update=True)

        now = datetime.now(UTC)
        cancelled_count = 0
        tickets_restored = 0
        refunds_initiated_count = 0
        total_refund_amount = Decimal("0.00")

        for booking in confirmed:
            payment = (
                PaymentRepository.get_by_id(db, booking.payment_id, for_update=True)
                if booking.payment_id is not None
                else None
            )
            had_captured_payment = bool(payment is not None and payment.razorpay_payment_id)

            _apply_cancellation_and_refund(
                booking=booking,
                event=event,
                sections_by_id=sections_by_id,
                payment=payment,
                reason=reason,
                gateway=gateway,
                now=now,
            )
            cancelled_count += 1
            tickets_restored += booking.tickets
            total_refund_amount += booking.total_price
            if had_captured_payment:
                refunds_initiated_count += 1

        db.commit()
        return BulkCancelResponse(
            event_id=event.id,
            cancelled_count=cancelled_count,
            tickets_restored=tickets_restored,
            refunds_initiated_count=refunds_initiated_count,
            total_refund_amount=total_refund_amount,
            currency="INR",
        )
