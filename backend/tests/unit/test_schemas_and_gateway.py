import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import ValidationError as PydanticValidationError

from app.core.exceptions import ValidationError
from app.schemas.auth import RegisterRequest
from app.schemas.booking import BookTicketsRequest
from app.schemas.event import AddSeatsRequest, EventCreate
from app.services.payment_gateway import FakePaymentGateway, to_paise, verify_razorpay_signature


def test_register_request_forbids_role_and_normalizes_email():
    valid = RegisterRequest(
        name="  Aarav Sharma ",
        email="  Aarav.Sharma@Example.IN ",
        password="StrongPassword123",
    )
    assert valid.name == "Aarav Sharma"
    assert valid.email == "aarav.sharma@example.in"

    with pytest.raises(PydanticValidationError):
        RegisterRequest(
            name="Hacker",
            email="hacker@example.in",
            password="StrongPassword123",
            role="admin",  # type: ignore[call-arg]
        )


def test_event_create_supports_single_and_multi_section_and_rejects_duplicates():
    future_dt = datetime.now(UTC) + timedelta(days=5)

    single = EventCreate(
        event_code="EVT-001",
        name="Indie Concert",
        venue="Mumbai Arena",
        category="concert",
        event_datetime=future_dt,
        ticket_price=Decimal("999.00"),
        seats_available=100,
    )
    assert single.ticket_price == Decimal("999.00")
    assert single.seats_available == 100

    multi = EventCreate(
        event_code="EVT-002",
        name="IPL Match",
        venue="Wankhede Stadium",
        category="sports",
        event_datetime=future_dt,
        sections=[
            {"name": "VIP Stand", "ticket_price": Decimal("4999.00"), "seats_available": 50},
            {"name": "East Stand", "ticket_price": Decimal("1299.00"), "seats_available": 200},
        ],
    )
    assert len(multi.sections) == 2

    with pytest.raises(PydanticValidationError):
        EventCreate(
            event_code="EVT-003",
            name="Dup Sections",
            venue="Pune",
            category="concert",
            event_datetime=future_dt,
            sections=[
                {"name": "VIP", "ticket_price": Decimal("2000"), "seats_available": 10},
                {"name": "vip", "ticket_price": Decimal("2500"), "seats_available": 10},
            ],
        )

    with pytest.raises(PydanticValidationError):
        EventCreate(
            event_code="EVT-004",
            name="Missing Price",
            venue="Pune",
            category="concert",
            event_datetime=future_dt,
        )


def test_book_tickets_request_validates_whole_numbers_and_unique_sections():
    s1 = uuid.uuid4()
    s2 = uuid.uuid4()

    assert BookTicketsRequest(tickets=2).tickets == 2
    multi = BookTicketsRequest(
        items=[{"section_id": s1, "tickets": 2}, {"section_id": s2, "tickets": 1}]
    )
    assert len(multi.items) == 2

    for bad_tickets in (0, -2, 1.5, True):
        with pytest.raises(PydanticValidationError):
            BookTicketsRequest(tickets=bad_tickets)  # type: ignore[arg-type]

    with pytest.raises(PydanticValidationError):
        BookTicketsRequest(
            items=[{"section_id": s1, "tickets": 1}, {"section_id": s1, "tickets": 2}]
        )

    with pytest.raises(PydanticValidationError):
        BookTicketsRequest()


def test_add_seats_request_requires_positive_whole_integer():
    assert AddSeatsRequest(seats=50).seats == 50
    for bad_seats in (0, -10, 2.5, False):
        with pytest.raises(PydanticValidationError):
            AddSeatsRequest(seats=bad_seats)  # type: ignore[arg-type]


def test_to_paise_and_razorpay_signature_verification():
    assert to_paise(Decimal("1499.50")) == 149950
    with pytest.raises(ValidationError):
        to_paise(Decimal("-1.00"))

    gateway = FakePaymentGateway(key_id="rzp_test_unit", key_secret="unit_secret_123")
    order = gateway.create_order(amount_paise=149950, currency="INR", receipt="rcpt_1")
    assert order["currency"] == "INR"
    assert order["amount"] == 149950

    payment_id = "pay_test_abc123"
    sig = gateway.sign_payment(order_id=order["id"], payment_id=payment_id)

    verify_razorpay_signature(
        order_id=order["id"],
        payment_id=payment_id,
        signature=sig,
        key_secret="unit_secret_123",
    )

    with pytest.raises(ValidationError, match="signature"):
        verify_razorpay_signature(
            order_id=order["id"],
            payment_id=payment_id,
            signature="tampered_sig",
            key_secret="unit_secret_123",
        )
