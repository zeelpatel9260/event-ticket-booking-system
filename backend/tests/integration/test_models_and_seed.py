from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.security import verify_password
from app.db.seed import seed_default_admin
from app.models.booking import Booking, BookingItem
from app.models.event import Event, EventSection
from app.models.user import User


@pytest.mark.integration
def test_seed_default_admin_is_idempotent(db_session):
    admin1 = seed_default_admin(db_session)
    admin2 = seed_default_admin(db_session)

    assert admin1.id == admin2.id
    assert admin1.email == settings.ADMIN_EMAIL.strip().lower()
    assert admin1.role == "admin"
    assert admin1.deleted_at is None
    assert verify_password(settings.ADMIN_PASSWORD, admin1.password_hash) is True

    admins = db_session.scalars(
        select(User).where(User.email == settings.ADMIN_EMAIL.strip().lower())
    ).all()
    assert len(admins) == 1


@pytest.mark.integration
def test_database_enforces_unique_event_code_and_non_negative_seats(db_session):
    future_dt = datetime.now(UTC) + timedelta(days=7)
    evt1 = Event(
        event_code="MUM-2026-01",
        name="Sunburn Mumbai",
        venue="MMRDA Grounds",
        category="concert",
        event_datetime=future_dt,
        currency="INR",
        ticket_price=Decimal("2499.00"),
        seats_available=100,
    )
    db_session.add(evt1)
    db_session.flush()

    dup = Event(
        event_code="MUM-2026-01",
        name="Duplicate Event",
        venue="Other Venue",
        category="concert",
        event_datetime=future_dt,
        currency="INR",
        ticket_price=Decimal("999.00"),
        seats_available=50,
    )
    db_session.add(dup)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    bad_section = EventSection(
        event_id=evt1.id,
        name="VIP",
        ticket_price=Decimal("4999.00"),
        seats_available=-5,
        sort_order=0,
    )
    db_session.add(bad_section)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.integration
def test_database_enforces_inr_currency_and_booking_item_constraints(db_session):
    future_dt = datetime.now(UTC) + timedelta(days=7)
    bad_currency_event = Event(
        event_code="USD-NOT-ALLOWED",
        name="Foreign Event",
        venue="Delhi",
        category="conference",
        event_datetime=future_dt,
        currency="USD",
        ticket_price=Decimal("100.00"),
        seats_available=10,
    )
    db_session.add(bad_currency_event)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()

    user = seed_default_admin(db_session)
    event = Event(
        event_code="BLR-TECH-01",
        name="PyCon India",
        venue="NIMHANS Convention Centre",
        category="conference",
        event_datetime=future_dt,
        currency="INR",
        ticket_price=Decimal("1500.00"),
        seats_available=20,
    )
    db_session.add(event)
    db_session.flush()

    section = EventSection(
        event_id=event.id,
        name="Standard Pass",
        ticket_price=Decimal("1500.00"),
        seats_available=20,
        sort_order=0,
    )
    db_session.add(section)
    db_session.flush()

    booking = Booking(
        user_id=user.id,
        event_id=event.id,
        tickets=1,
        currency="INR",
        total_price=Decimal("1500.00"),
        status="confirmed",
        refund_status="none",
        refund_amount=Decimal("0.00"),
    )
    db_session.add(booking)
    db_session.flush()

    bad_item = BookingItem(
        booking_id=booking.id,
        section_id=section.id,
        section_name_snapshot="Standard Pass",
        unit_price_snapshot=Decimal("1500.00"),
        tickets=0,
        subtotal_price=Decimal("0.00"),
    )
    db_session.add(bad_item)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
