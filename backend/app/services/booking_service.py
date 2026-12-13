import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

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
from app.schemas.booking import (
    AdminCancelBookingRequest,
    BookingItemRequest,
    BookTicketsRequest,
    BulkCancelResponse,
    RefundPreviewOut,
)
from app.schemas.event import default_cancellation_policy
from app.schemas.payment import (
    CreateOrderRequest,
    CreateOrderResponse,
    VerifyPaymentAndBookRequest,
)
from app.services.payment_gateway import PaymentGateway, to_paise


def _normalize_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def evaluate_refund_policy(
    *,
    policy: dict[str, Any] | None,
    total_price: Decimal,
    event_datetime: datetime,
    reference_time: datetime,
    refund_mode: str = "policy",
) -> tuple[int, Decimal, float, str]:
    """Return (refund_percentage, refund_amount_inr, hours_before_event, rule_summary)."""
    evt_utc = _normalize_utc(event_datetime)
    ref_utc = _normalize_utc(reference_time)
    hours_before = round((evt_utc - ref_utc).total_seconds() / 3600.0, 2)

    if refund_mode == "full":
        return 100, total_price, hours_before, "Admin full refund (100%)"

    effective = policy or default_cancellation_policy()
    if effective.get("no_refund"):
        return 0, Decimal("0.00"), hours_before, "No refund policy once booked"

    rules = effective.get("rules") or []
    matching = [
        rule for rule in rules if hours_before >= float(rule.get("hours_before", 0))
    ]
    if not matching:
        return (
            0,
            Decimal("0.00"),
            hours_before,
            "Past cancellation refund deadline (0%)",
        )

    best_rule = max(matching, key=lambda r: int(r.get("refund_percentage", 0)))
    pct = int(best_rule["refund_percentage"])
    req_hours = int(best_rule["hours_before"])
    amount = (total_price * Decimal(pct) / Decimal(100)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    label = (
        f"{pct}% refund ({req_hours}+ hrs before event)"
        if req_hours > 0
        else f"{pct}% refund before event start"
    )
    return pct, amount, hours_before, label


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
    if event.is_booking_paused:
        raise ConflictError("Bookings are currently paused for this event.")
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
    refund_amount: Decimal,
) -> None:
    """Restore seats, mark booking cancelled, and trigger Razorpay refund when amount > 0."""
    for item in booking.items:
        sec = sections_by_id.get(item.section_id)
        if sec is not None:
            sec.seats_available += item.tickets

    event.seats_available = sum(sec.seats_available for sec in sections_by_id.values())

    if refund_amount > Decimal("0.00"):
        if payment is not None and payment.razorpay_payment_id:
            refund_paise = to_paise(refund_amount)
            refund_resp = gateway.refund_payment(
                payment_id=payment.razorpay_payment_id,
                amount_paise=refund_paise,
                notes={"booking_id": str(booking.id), "reason": reason},
            )
            payment.razorpay_refund_id = refund_resp.get("id")
            payment.refund_amount = refund_amount
            payment.refunded_at = now
            payment.status = (
                "refunded" if refund_resp.get("status") == "processed" else "refund_initiated"
            )
        booking.refund_status = "initiated"
        booking.refund_amount = refund_amount
        booking.refund_initiated_at = now
    else:
        booking.refund_status = "none"
        booking.refund_amount = Decimal("0.00")
        booking.refund_initiated_at = None

    booking.status = "cancelled"
    booking.cancelled_at = now
    booking.cancellation_reason = reason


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
        now = datetime.now(UTC)
        _ensure_upcoming_and_seats(event, resolved, now)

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
            policy_accepted_at=now,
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

        return BookingService._confirm_booking(
            db=db,
            user=user,
            event_id=payment.event_id,
            tickets=None,
            section_id=None,
            items=requested_items,
            payment=payment,
            razorpay_payment_id=payload.razorpay_payment_id,
            razorpay_signature=payload.razorpay_signature,
            policy_accepted_at=payment.policy_accepted_at or datetime.now(UTC),
        )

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
            policy_accepted_at=datetime.now(UTC),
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
        policy_accepted_at: datetime | None = None,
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
        now = datetime.now(UTC)
        _ensure_upcoming_and_seats(event, resolved, now)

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
            cancellation_policy_snapshot=event.cancellation_policy,
            policy_accepted_at=policy_accepted_at or now,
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
    def list_event_bookings_for_admin(db: Session, event_id: uuid.UUID) -> list[Booking]:
        event = EventRepository.get_by_id(db, event_id, include_deleted=True)
        if event is None:
            raise NotFoundError("Event not found.")
        return BookingRepository.list_all_for_event(db, event.id)

    @staticmethod
    def preview_refund(
        db: Session,
        *,
        booking_id: uuid.UUID,
        event_id: uuid.UUID | None = None,
        actor_user: User | None = None,
        refund_mode: str = "policy",
        requested_at: datetime | None = None,
    ) -> RefundPreviewOut:
        booking = BookingRepository.get_by_id(db, booking_id)
        if booking is None:
            raise NotFoundError("Booking not found.")
        if event_id is not None and booking.event_id != event_id:
            raise NotFoundError("Booking does not belong to this event.")
        if actor_user is not None and booking.user_id != actor_user.id:
            raise ForbiddenError("You can only preview refunds for your own bookings.")

        event = booking.event or EventRepository.get_by_id(db, booking.event_id)
        if event is None:
            raise NotFoundError("Associated event not found.")

        ref_time = _normalize_utc(requested_at) if requested_at is not None else datetime.now(UTC)
        if requested_at is not None and ref_time < _normalize_utc(booking.booked_at):
            raise ValidationError("Request time cannot be earlier than the booking time.")

        pct, amount, hours_before, rule_label = evaluate_refund_policy(
            policy=booking.cancellation_policy_snapshot or event.cancellation_policy,
            total_price=booking.total_price,
            event_datetime=event.event_datetime,
            reference_time=ref_time,
            refund_mode=refund_mode,
        )
        return RefundPreviewOut(
            booking_id=booking.id,
            total_paid=booking.total_price,
            refund_percentage=pct,
            refund_amount=amount,
            currency=booking.currency,
            hours_before_event=hours_before,
            applied_rule=rule_label,
            refund_mode="full" if refund_mode == "full" else "policy",
        )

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

        _, refund_amount, _, _ = evaluate_refund_policy(
            policy=booking.cancellation_policy_snapshot or event.cancellation_policy,
            total_price=booking.total_price,
            event_datetime=event.event_datetime,
            reference_time=now,
            refund_mode="policy",
        )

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
            refund_amount=refund_amount,
        )

        db.commit()
        db.expire_all()
        refreshed = BookingRepository.get_by_id(db, booking.id)
        assert refreshed is not None
        return refreshed

    @staticmethod
    def admin_cancel_booking_with_refund(
        db: Session,
        *,
        event_id: uuid.UUID,
        booking_id: uuid.UUID,
        payload: AdminCancelBookingRequest,
        gateway: PaymentGateway,
    ) -> Booking:
        booking = BookingRepository.get_by_id(db, booking_id, for_update=True)
        if booking is None or booking.event_id != event_id:
            raise NotFoundError("Booking not found for this event.")
        if booking.status == "cancelled":
            raise ConflictError("This booking has already been cancelled.")

        event = EventRepository.get_by_id(db, event_id, for_update=True)
        if event is None:
            raise NotFoundError("Event not found.")

        now = datetime.now(UTC)
        ref_time = (
            _normalize_utc(payload.requested_at) if payload.requested_at is not None else now
        )
        if payload.requested_at is not None and ref_time < _normalize_utc(booking.booked_at):
            raise ValidationError("Request time cannot be earlier than the booking time.")

        _, refund_amount, _, _ = evaluate_refund_policy(
            policy=booking.cancellation_policy_snapshot or event.cancellation_policy,
            total_price=booking.total_price,
            event_datetime=event.event_datetime,
            reference_time=ref_time,
            refund_mode=payload.refund_mode,
        )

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
            reason=payload.reason or "cancelled_by_admin",
            gateway=gateway,
            now=now,
            refund_amount=refund_amount,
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
                refund_amount=booking.total_price,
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
