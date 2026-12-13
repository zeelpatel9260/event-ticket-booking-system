from decimal import Decimal

import pytest

from app.models.event import Event, EventSection
from tests.factories import future_iso, login_seeded_admin, register_and_login_user


def _setup_event_with_bookings(client, db_session, fake_gateway, code="ADMIN-EVT-01"):
    _, user1_headers = register_and_login_user(client, email="vipfan@example.in")
    _, user2_headers = register_and_login_user(client, email="genfan@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    event = client.post(
        "/api/events",
        json={
            "event_code": code,
            "name": "Mumbai Music Gala",
            "venue": "BKC Grounds",
            "category": "concert",
            "event_datetime": future_iso(days=15),
            "sections": [
                {"name": "VIP", "ticket_price": "2500.00", "seats_available": 10, "sort_order": 0},
                {
                    "name": "General",
                    "ticket_price": "800.00",
                    "seats_available": 20,
                    "sort_order": 1,
                },
            ],
        },
        headers=admin_headers,
    ).json()

    vip = next(s for s in event["sections"] if s["name"] == "VIP")
    general = next(s for s in event["sections"] if s["name"] == "General")

    order1 = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "items": [{"section_id": vip["id"], "tickets": 2}]},
        headers=user1_headers,
    ).json()
    sig1 = fake_gateway.sign_payment(order1["razorpay_order_id"], "pay_test_bulk_1")
    client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order1["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_bulk_1",
            "razorpay_signature": sig1,
        },
        headers=user1_headers,
    )

    order2 = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "items": [{"section_id": general["id"], "tickets": 3}]},
        headers=user2_headers,
    ).json()
    sig2 = fake_gateway.sign_payment(order2["razorpay_order_id"], "pay_test_bulk_2")
    client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order2["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_bulk_2",
            "razorpay_signature": sig2,
        },
        headers=user2_headers,
    )

    return event, user1_headers, user2_headers, admin_headers


@pytest.mark.integration
def test_delete_event_rejects_with_409_when_confirmed_bookings_exist(
    client, db_session, fake_gateway
):
    event, user1_headers, _, admin_headers = _setup_event_with_bookings(
        client, db_session, fake_gateway, code="DEL-GUARD-01"
    )

    assert (
        client.delete(f"/api/events/{event['id']}", headers=user1_headers).status_code == 403
    )

    blocked = client.delete(f"/api/events/{event['id']}", headers=admin_headers)
    assert blocked.status_code == 409
    assert "cancel all" in blocked.json()["detail"].lower()

    db_session.expire_all()
    ev_row = db_session.get(Event, event["id"])
    assert ev_row is not None
    assert ev_row.deleted_at is None


@pytest.mark.integration
def test_admin_cancel_all_bookings_initiates_refunds_and_allows_soft_delete(
    client, db_session, fake_gateway
):
    event, user1_headers, user2_headers, admin_headers = _setup_event_with_bookings(
        client, db_session, fake_gateway, code="BULK-CAN-01"
    )

    # Regular user cannot bulk cancel
    assert (
        client.post(
            f"/api/events/{event['id']}/cancel-all-bookings", headers=user1_headers
        ).status_code
        == 403
    )

    # Admin single-click cancel all bookings & initiate Razorpay refunds
    bulk = client.post(
        f"/api/events/{event['id']}/cancel-all-bookings",
        json={"reason": "event_cancelled_by_admin"},
        headers=admin_headers,
    )
    assert bulk.status_code == 200
    summary = bulk.json()
    assert summary["cancelled_count"] == 2
    assert summary["tickets_restored"] == 5
    assert summary["refunds_initiated_count"] == 2
    assert Decimal(summary["total_refund_amount"]) == Decimal("7400.00")
    assert summary["currency"] == "INR"
    assert len(fake_gateway.refunds) == 2

    # Both users see cancelled booking + refund IDs in /api/bookings/me
    b1 = client.get("/api/bookings/me", headers=user1_headers).json()[0]
    b2 = client.get("/api/bookings/me", headers=user2_headers).json()[0]
    assert b1["status"] == "cancelled"
    assert b1["refund_status"] == "initiated"
    assert b1["cancellation_reason"] == "event_cancelled_by_admin"
    assert b1["payment"]["razorpay_refund_id"].startswith("rfnd_test_")
    assert b2["status"] == "cancelled"
    assert b2["payment"]["razorpay_refund_id"].startswith("rfnd_test_")

    # Repeating bulk-cancel is idempotent and does not trigger duplicate refunds
    repeat = client.post(
        f"/api/events/{event['id']}/cancel-all-bookings",
        headers=admin_headers,
    )
    assert repeat.status_code == 200
    assert repeat.json()["cancelled_count"] == 0
    assert len(fake_gateway.refunds) == 2

    # Now Admin can soft-delete the event
    deleted = client.delete(f"/api/events/{event['id']}", headers=admin_headers)
    assert deleted.status_code == 200
    assert deleted.json()["id"] == event["id"]

    # Soft delete only: row remains in DB with deleted_at set on event & sections
    db_session.expire_all()
    ev_row = db_session.get(Event, event["id"])
    assert ev_row is not None
    assert ev_row.deleted_at is not None

    for sec in event["sections"]:
        sec_row = db_session.get(EventSection, sec["id"])
        assert sec_row is not None
        assert sec_row.deleted_at is not None

    # Hidden from upcoming list and cannot be deleted twice
    listing = client.get("/api/events", headers=user1_headers).json()
    assert all(e["id"] != event["id"] for e in listing)
    assert client.delete(f"/api/events/{event['id']}", headers=admin_headers).status_code == 404
