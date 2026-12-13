from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.core.config import settings
from app.models.event import Event, EventSection
from tests.factories import future_iso, login_seeded_admin, past_iso, register_and_login_user


def _create_multi_section_event(client, admin_headers, code="PAY-CONC-01") -> dict:
    resp = client.post(
        "/api/events",
        json={
            "event_code": code,
            "name": "AR Rahman Live",
            "venue": "JLN Stadium, Chennai",
            "category": "concert",
            "event_datetime": future_iso(days=14),
            "sections": [
                {"name": "VIP", "ticket_price": "3000.00", "seats_available": 10, "sort_order": 0},
                {
                    "name": "General",
                    "ticket_price": "1000.00",
                    "seats_available": 50,
                    "sort_order": 1,
                },
            ],
        },
        headers=admin_headers,
    )
    assert resp.status_code == 201
    return resp.json()


@pytest.mark.integration
def test_razorpay_multi_section_checkout_creates_booking_and_snapshots_inr_prices(
    client, db_session, fake_gateway
):
    _, user_headers = register_and_login_user(client, email="buyer1@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)
    event = _create_multi_section_event(client, admin_headers)
    vip = next(s for s in event["sections"] if s["name"] == "VIP")
    general = next(s for s in event["sections"] if s["name"] == "General")

    order_resp = client.post(
        "/api/payments/create-order",
        json={
            "event_id": event["id"],
            "items": [
                {"section_id": vip["id"], "tickets": 2},
                {"section_id": general["id"], "tickets": 3},
            ],
        },
        headers=user_headers,
    )
    assert order_resp.status_code == 201
    order_data = order_resp.json()
    assert order_data["currency"] == "INR"
    assert Decimal(order_data["amount"]) == Decimal("9000.00")
    assert order_data["amount_paise"] == 900000
    assert order_data["razorpay_order_id"].startswith("order_test_")

    rzp_pay_id = "pay_test_multi_001"
    sig = fake_gateway.sign_payment(order_data["razorpay_order_id"], rzp_pay_id)

    book_resp = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order_data["razorpay_order_id"],
            "razorpay_payment_id": rzp_pay_id,
            "razorpay_signature": sig,
        },
        headers=user_headers,
    )
    assert book_resp.status_code == 201
    booking = book_resp.json()
    assert booking["status"] == "confirmed"
    assert booking["currency"] == "INR"
    assert booking["tickets"] == 5
    assert Decimal(booking["total_price"]) == Decimal("9000.00")
    assert len(booking["items"]) == 2
    assert booking["payment"]["razorpay_payment_id"] == rzp_pay_id

    # Verify section and parent seat counts decreased atomically
    events_after = client.get("/api/events", headers=user_headers).json()
    ev_after = next(e for e in events_after if e["id"] == event["id"])
    assert ev_after["seats_available"] == 55
    assert next(s for s in ev_after["sections"] if s["id"] == vip["id"])["seats_available"] == 8
    assert (
        next(s for s in ev_after["sections"] if s["id"] == general["id"])["seats_available"] == 47
    )

    # Admin updates VIP price later -> booking snapshot must NOT change
    client.put(
        f"/api/events/{event['id']}",
        json={
            "sections": [
                {"id": vip["id"], "name": "VIP", "ticket_price": "4000.00", "seats_available": 8},
                {
                    "id": general["id"],
                    "name": "General",
                    "ticket_price": "1000.00",
                    "seats_available": 47,
                },
            ]
        },
        headers=admin_headers,
    )

    my_bookings = client.get("/api/bookings/me", headers=user_headers)
    assert my_bookings.status_code == 200
    assert len(my_bookings.json()) == 1
    assert Decimal(my_bookings.json()[0]["total_price"]) == Decimal("9000.00")

    my_payments = client.get("/api/payments/me", headers=user_headers)
    assert my_payments.status_code == 200
    assert len(my_payments.json()) == 1
    assert my_payments.json()[0]["status"] == "captured"


@pytest.mark.integration
def test_payment_verification_rejects_bad_signature_wrong_user_and_replay(
    client, db_session, fake_gateway
):
    _, user1_headers = register_and_login_user(client, email="u1@example.in")
    _, user2_headers = register_and_login_user(client, email="u2@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)
    event = _create_multi_section_event(client, admin_headers, code="PAY-SEC-01")
    vip = next(s for s in event["sections"] if s["name"] == "VIP")

    order = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "items": [{"section_id": vip["id"], "tickets": 1}]},
        headers=user1_headers,
    ).json()

    bad_sig = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_bad",
            "razorpay_signature": "invalid_signature",
        },
        headers=user1_headers,
    )
    assert bad_sig.status_code == 400

    good_sig = fake_gateway.sign_payment(order["razorpay_order_id"], "pay_test_valid_1")
    wrong_user = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_valid_1",
            "razorpay_signature": good_sig,
        },
        headers=user2_headers,
    )
    assert wrong_user.status_code == 403

    first_ok = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_valid_1",
            "razorpay_signature": good_sig,
        },
        headers=user1_headers,
    )
    assert first_ok.status_code == 201

    replay = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_valid_1",
            "razorpay_signature": good_sig,
        },
        headers=user1_headers,
    )
    assert replay.status_code == 409


@pytest.mark.integration
def test_direct_book_endpoint_enforces_razorpay_or_pdf_mode_and_seat_rules(
    client, db_session, monkeypatch, fake_gateway
):
    _, user_headers = register_and_login_user(client, email="direct@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    single = client.post(
        "/api/events",
        json={
            "event_code": "DIR-01",
            "name": "Mumbai Theatre Play",
            "venue": "Prithvi Theatre",
            "category": "theatre",
            "event_datetime": future_iso(days=6),
            "ticket_price": "600.00",
            "seats_available": 5,
        },
        headers=admin_headers,
    ).json()

    past_event = Event(
        event_code="DIR-PAST",
        name="Past Play",
        venue="Prithvi Theatre",
        category="theatre",
        event_datetime=datetime.fromisoformat(past_iso(days=1)),
        currency="INR",
        ticket_price=Decimal("600.00"),
        seats_available=5,
    )
    db_session.add(past_event)
    db_session.flush()
    db_session.add(
        EventSection(
            event_id=past_event.id,
            name="General Admission",
            ticket_price=Decimal("600.00"),
            seats_available=5,
            sort_order=0,
        )
    )
    db_session.commit()
    past = {"id": str(past_event.id)}

    # In Razorpay-required mode, missing payment proof returns 402
    monkeypatch.setattr(settings, "REQUIRE_RAZORPAY_FOR_BOOKING", True)
    unpaid = client.post(
        f"/api/events/{single['id']}/book",
        json={"tickets": 2},
        headers=user_headers,
    )
    assert unpaid.status_code == 402

    # With Razorpay proof on /api/events/{id}/book, it succeeds
    order = client.post(
        "/api/payments/create-order",
        json={"event_id": single["id"], "tickets": 2},
        headers=user_headers,
    ).json()
    sig = fake_gateway.sign_payment(order["razorpay_order_id"], "pay_test_dir_1")
    paid_book = client.post(
        f"/api/events/{single['id']}/book",
        json={
            "tickets": 2,
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_dir_1",
            "razorpay_signature": sig,
        },
        headers=user_headers,
    )
    assert paid_book.status_code == 201
    assert paid_book.json()["tickets"] == 2

    # In direct PDF-compatible mode (REQUIRE_RAZORPAY_FOR_BOOKING=False)
    monkeypatch.setattr(settings, "REQUIRE_RAZORPAY_FOR_BOOKING", False)
    too_many = client.post(
        f"/api/events/{single['id']}/book",
        json={"tickets": 10},
        headers=user_headers,
    )
    assert too_many.status_code == 409

    bad_past = client.post(
        f"/api/events/{past['id']}/book",
        json={"tickets": 1},
        headers=user_headers,
    )
    assert bad_past.status_code == 400

    # Seats remain 3 after rejected requests
    ev = next(
        e for e in client.get("/api/events", headers=user_headers).json() if e["id"] == single["id"]
    )
    assert ev["seats_available"] == 3


@pytest.mark.integration
def test_user_cancels_booking_restores_seats_and_initiates_razorpay_refund(
    client, db_session, fake_gateway
):
    _, user_headers = register_and_login_user(client, email="canceller@example.in")
    _, other_headers = register_and_login_user(client, email="other@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)
    event = _create_multi_section_event(client, admin_headers, code="CAN-01")
    vip = next(s for s in event["sections"] if s["name"] == "VIP")
    general = next(s for s in event["sections"] if s["name"] == "General")

    order = client.post(
        "/api/payments/create-order",
        json={
            "event_id": event["id"],
            "items": [
                {"section_id": vip["id"], "tickets": 2},
                {"section_id": general["id"], "tickets": 3},
            ],
        },
        headers=user_headers,
    ).json()
    sig = fake_gateway.sign_payment(order["razorpay_order_id"], "pay_test_can_1")
    booking = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_can_1",
            "razorpay_signature": sig,
        },
        headers=user_headers,
    ).json()

    # Other user cannot cancel
    assert (
        client.post(f"/api/bookings/{booking['id']}/cancel", headers=other_headers).status_code
        == 403
    )

    # Owner cancels before event starts
    cancelled = client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)
    assert cancelled.status_code == 200
    c_data = cancelled.json()
    assert c_data["status"] == "cancelled"
    assert c_data["refund_status"] == "initiated"
    assert Decimal(c_data["refund_amount"]) == Decimal("9000.00")
    assert c_data["payment"]["razorpay_refund_id"].startswith("rfnd_test_")
    assert len(fake_gateway.refunds) == 1
    assert fake_gateway.refunds[0]["amount"] == 900000

    # Seats restored across both sections and parent event
    ev_after = next(
        e for e in client.get("/api/events", headers=user_headers).json() if e["id"] == event["id"]
    )
    assert ev_after["seats_available"] == 60
    assert next(s for s in ev_after["sections"] if s["id"] == vip["id"])["seats_available"] == 10
    assert (
        next(s for s in ev_after["sections"] if s["id"] == general["id"])["seats_available"] == 50
    )

    # Double cancellation rejected with 409 and no second refund
    double_cancel = client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)
    assert double_cancel.status_code == 409
    assert len(fake_gateway.refunds) == 1


@pytest.mark.integration
def test_cancel_rejected_after_event_starts(client, db_session, fake_gateway):
    _, user_headers = register_and_login_user(client, email="late@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)
    event = _create_multi_section_event(client, admin_headers, code="LATE-01")
    vip = next(s for s in event["sections"] if s["name"] == "VIP")

    order = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "items": [{"section_id": vip["id"], "tickets": 1}]},
        headers=user_headers,
    ).json()
    sig = fake_gateway.sign_payment(order["razorpay_order_id"], "pay_test_late_1")
    booking = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_late_1",
            "razorpay_signature": sig,
        },
        headers=user_headers,
    ).json()

    # Fast-forward event start into the past
    ev_row = db_session.get(Event, event["id"])
    assert ev_row is not None
    ev_row.event_datetime = datetime.now(UTC) - timedelta(hours=1)
    db_session.commit()

    late_cancel = client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)
    assert late_cancel.status_code == 400
    assert len(fake_gateway.refunds) == 0
