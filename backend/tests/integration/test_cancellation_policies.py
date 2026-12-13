from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.models.booking import Booking
from app.models.event import Event
from tests.factories import future_iso, login_seeded_admin, register_and_login_user


@pytest.mark.integration
def test_admin_creates_and_updates_tiered_and_no_refund_policies(client, db_session):
    _, admin_headers = login_seeded_admin(client, db_session)

    tiered_resp = client.post(
        "/api/events",
        json={
            "event_code": "POL-01",
            "name": "Sunburn Goa",
            "venue": "Vagator, Goa",
            "category": "concert",
            "event_datetime": future_iso(days=10),
            "ticket_price": "2000.00",
            "seats_available": 50,
            "cancellation_policy": {
                "no_refund": False,
                "rules": [
                    {"hours_before": 48, "refund_percentage": 90},
                    {"hours_before": 24, "refund_percentage": 50},
                ],
            },
        },
        headers=admin_headers,
    )
    assert tiered_resp.status_code == 201
    ev = tiered_resp.json()
    assert ev["cancellation_policy"]["no_refund"] is False
    assert len(ev["cancellation_policy"]["rules"]) == 2

    # Update to no_refund
    updated = client.put(
        f"/api/events/{ev['id']}",
        json={"cancellation_policy": {"no_refund": True, "rules": []}},
        headers=admin_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["cancellation_policy"]["no_refund"] is True

    # Invalid percentage rejected
    bad = client.post(
        "/api/events",
        json={
            "event_code": "POL-BAD",
            "name": "Invalid Policy",
            "venue": "Pune",
            "category": "concert",
            "event_datetime": future_iso(days=5),
            "ticket_price": "1000.00",
            "seats_available": 10,
            "cancellation_policy": {
                "no_refund": False,
                "rules": [{"hours_before": 24, "refund_percentage": 150}],
            },
        },
        headers=admin_headers,
    )
    assert bad.status_code == 422


@pytest.mark.integration
def test_booking_requires_policy_confirmation_and_user_cancel_applies_tiered_refund(
    client, db_session, fake_gateway
):
    _, user_headers = register_and_login_user(client, email="policyfan@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    # Event starts ~36 hours from now -> 50% tier applies (>=24h, <48h)
    event_dt = (datetime.now(UTC) + timedelta(hours=36)).isoformat()
    event = client.post(
        "/api/events",
        json={
            "event_code": "POL-TIER-36H",
            "name": "Comedy Special",
            "venue": "NCPA, Mumbai",
            "category": "theatre",
            "event_datetime": event_dt,
            "ticket_price": "1000.00",
            "seats_available": 20,
            "cancellation_policy": {
                "no_refund": False,
                "rules": [
                    {"hours_before": 48, "refund_percentage": 90},
                    {"hours_before": 24, "refund_percentage": 50},
                ],
            },
        },
        headers=admin_headers,
    ).json()

    # Must confirm cancellation policy when creating order
    unconfirmed = client.post(
        "/api/payments/create-order",
        json={
            "event_id": event["id"],
            "tickets": 2,
            "accepted_cancellation_policy": False,
        },
        headers=user_headers,
    )
    assert unconfirmed.status_code == 422

    order = client.post(
        "/api/payments/create-order",
        json={
            "event_id": event["id"],
            "tickets": 2,
            "accepted_cancellation_policy": True,
        },
        headers=user_headers,
    ).json()
    sig = fake_gateway.sign_payment(order["razorpay_order_id"], "pay_test_pol_1")
    booking = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_pol_1",
            "razorpay_signature": sig,
        },
        headers=user_headers,
    ).json()
    assert booking["policy_accepted_at"] is not None

    # Admin changing event policy later must NOT alter existing booking's snapshot
    client.put(
        f"/api/events/{event['id']}",
        json={"cancellation_policy": {"no_refund": True, "rules": []}},
        headers=admin_headers,
    )

    preview = client.get(
        f"/api/bookings/{booking['id']}/refund-preview", headers=user_headers
    )
    assert preview.status_code == 200
    assert preview.json()["refund_percentage"] == 50
    assert Decimal(preview.json()["refund_amount"]) == Decimal("1000.00")

    cancelled = client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert Decimal(cancelled.json()["refund_amount"]) == Decimal("1000.00")
    assert len(fake_gateway.refunds) == 1
    assert fake_gateway.refunds[0]["amount"] == 100000


@pytest.mark.integration
def test_no_refund_policy_cancels_with_zero_refund_and_no_gateway_refund(
    client, db_session, fake_gateway
):
    _, user_headers = register_and_login_user(client, email="norefund@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    event = client.post(
        "/api/events",
        json={
            "event_code": "POL-NR-01",
            "name": "Final Match",
            "venue": "Eden Gardens, Kolkata",
            "category": "sports",
            "event_datetime": future_iso(days=5),
            "ticket_price": "1500.00",
            "seats_available": 10,
            "cancellation_policy": {"no_refund": True, "rules": []},
        },
        headers=admin_headers,
    ).json()

    order = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "tickets": 2, "accepted_cancellation_policy": True},
        headers=user_headers,
    ).json()
    sig = fake_gateway.sign_payment(order["razorpay_order_id"], "pay_test_nr_1")
    booking = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_nr_1",
            "razorpay_signature": sig,
        },
        headers=user_headers,
    ).json()

    cancelled = client.post(f"/api/bookings/{booking['id']}/cancel", headers=user_headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["refund_status"] == "none"
    assert Decimal(cancelled.json()["refund_amount"]) == Decimal("0.00")
    assert len(fake_gateway.refunds) == 0


@pytest.mark.integration
def test_admin_views_event_bookings_and_processes_policy_or_full_refund(
    client, db_session, fake_gateway
):
    user1, user1_headers = register_and_login_user(
        client, name="Vikram Rao", email="vikram@example.in"
    )
    _, user2_headers = register_and_login_user(
        client, name="Neha Kulkarni", email="neha@example.in"
    )
    _, admin_headers = login_seeded_admin(client, db_session)

    event = client.post(
        "/api/events",
        json={
            "event_code": "ADM-BKG-01",
            "name": "Tech Expo",
            "venue": "BIEC, Bengaluru",
            "category": "conference",
            "event_datetime": future_iso(days=5),
            "ticket_price": "2000.00",
            "seats_available": 20,
            "cancellation_policy": {
                "no_refund": False,
                "rules": [
                    {"hours_before": 48, "refund_percentage": 90},
                    {"hours_before": 24, "refund_percentage": 50},
                ],
            },
        },
        headers=admin_headers,
    ).json()

    # Create two bookings
    o1 = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "tickets": 1, "accepted_cancellation_policy": True},
        headers=user1_headers,
    ).json()
    b1 = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": o1["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_adm_1",
            "razorpay_signature": fake_gateway.sign_payment(
                o1["razorpay_order_id"], "pay_test_adm_1"
            ),
        },
        headers=user1_headers,
    ).json()

    o2 = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "tickets": 2, "accepted_cancellation_policy": True},
        headers=user2_headers,
    ).json()
    b2 = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": o2["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_adm_2",
            "razorpay_signature": fake_gateway.sign_payment(
                o2["razorpay_order_id"], "pay_test_adm_2"
            ),
        },
        headers=user2_headers,
    ).json()

    # Non-admin cannot view event bookings
    assert (
        client.get(f"/api/events/{event['id']}/bookings", headers=user1_headers).status_code
        == 403
    )

    # Admin sees booked ticket details + user details
    list_resp = client.get(f"/api/events/{event['id']}/bookings", headers=admin_headers)
    assert list_resp.status_code == 200
    bookings = list_resp.json()
    assert len(bookings) == 2
    b1_row = next(b for b in bookings if b["id"] == b1["id"])
    assert b1_row["user"]["name"] == user1["name"]
    assert b1_row["user"]["email"] == "vikram@example.in"

    # Simulate event now being only 12 hours away (booked 72h before event)
    ev_row = db_session.get(Event, event["id"])
    b1_row_db = db_session.get(Booking, b1["id"])
    assert ev_row is not None and b1_row_db is not None
    ev_row.event_datetime = datetime.now(UTC) + timedelta(hours=12)
    b1_row_db.booked_at = ev_row.event_datetime - timedelta(hours=72)
    db_session.commit()

    # Request time earlier than booking time is rejected
    too_early = (b1_row_db.booked_at - timedelta(hours=2)).isoformat()
    assert (
        client.get(
            f"/api/events/{event['id']}/bookings/{b1['id']}/refund-preview",
            params={"refund_mode": "policy", "requested_at": too_early},
            headers=admin_headers,
        ).status_code
        == 400
    )

    # Admin previews b1 with user's request time 50 hours before event -> 90% refund!
    req_time_50h = (ev_row.event_datetime - timedelta(hours=50)).isoformat()
    preview_req = client.get(
        f"/api/events/{event['id']}/bookings/{b1['id']}/refund-preview",
        params={"refund_mode": "policy", "requested_at": req_time_50h},
        headers=admin_headers,
    )
    assert preview_req.status_code == 200
    assert preview_req.json()["refund_percentage"] == 90
    assert Decimal(preview_req.json()["refund_amount"]) == Decimal("1800.00")

    # Admin processes b1 refund at requested_at (50h before) -> ₹1800 refunded
    cancel_b1 = client.post(
        f"/api/events/{event['id']}/bookings/{b1['id']}/cancel-refund",
        json={
            "refund_mode": "policy",
            "requested_at": req_time_50h,
            "reason": "user_requested_earlier",
        },
        headers=admin_headers,
    )
    assert cancel_b1.status_code == 200
    assert Decimal(cancel_b1.json()["refund_amount"]) == Decimal("1800.00")
    assert fake_gateway.refunds[0]["amount"] == 180000

    # Admin previews & processes b2 with full refund (100%)
    preview_full = client.get(
        f"/api/events/{event['id']}/bookings/{b2['id']}/refund-preview",
        params={"refund_mode": "full"},
        headers=admin_headers,
    )
    assert preview_full.status_code == 200
    assert preview_full.json()["refund_percentage"] == 100
    assert Decimal(preview_full.json()["refund_amount"]) == Decimal("4000.00")

    cancel_b2 = client.post(
        f"/api/events/{event['id']}/bookings/{b2['id']}/cancel-refund",
        json={"refund_mode": "full", "reason": "admin_goodwill_full_refund"},
        headers=admin_headers,
    )
    assert cancel_b2.status_code == 200
    assert Decimal(cancel_b2.json()["refund_amount"]) == Decimal("4000.00")
    assert fake_gateway.refunds[1]["amount"] == 400000
