import pytest

from app.core.config import settings
from tests.factories import future_iso, login_seeded_admin, register_and_login_user


@pytest.mark.integration
def test_soft_deleted_events_visible_to_admin_only(client, db_session, fake_gateway):
    _, user_headers = register_and_login_user(client, email="fan_del@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    event = client.post(
        "/api/events",
        json={
            "event_code": "VIS-DEL-01",
            "name": "Archived Concert",
            "venue": "Pune Arena",
            "category": "concert",
            "event_datetime": future_iso(days=10),
            "ticket_price": "1200.00",
            "seats_available": 30,
        },
        headers=admin_headers,
    ).json()

    # Book & cancel so event can be soft-deleted while retaining historical booking
    order = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "tickets": 2, "accepted_cancellation_policy": True},
        headers=user_headers,
    ).json()
    sig = fake_gateway.sign_payment(order["razorpay_order_id"], "pay_test_vis_1")
    client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_vis_1",
            "razorpay_signature": sig,
        },
        headers=user_headers,
    )
    client.post(f"/api/events/{event['id']}/cancel-all-bookings", headers=admin_headers)
    assert client.delete(f"/api/events/{event['id']}", headers=admin_headers).status_code == 200

    # Regular user forbidden from include_deleted=true and does not see deleted event
    assert (
        client.get("/api/events/search?include_deleted=true", headers=user_headers).status_code
        == 403
    )
    assert all(
        e["id"] != event["id"] for e in client.get("/api/events", headers=user_headers).json()
    )

    # Admin sees soft-deleted event with deleted_at populated
    admin_list = client.get(
        "/api/events/search",
        params={"include_past": True, "include_deleted": True},
        headers=admin_headers,
    )
    assert admin_list.status_code == 200
    found = next((e for e in admin_list.json() if e["id"] == event["id"]), None)
    assert found is not None
    assert found["deleted_at"] is not None

    # Admin can still inspect historical bookings on a soft-deleted event
    hist = client.get(f"/api/events/{event['id']}/bookings", headers=admin_headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 1


@pytest.mark.integration
def test_admin_pause_and_resume_booking_blocks_and_restores_booking(
    client, db_session, monkeypatch, fake_gateway
):
    _, user_headers = register_and_login_user(client, email="pausefan@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    event = client.post(
        "/api/events",
        json={
            "event_code": "PAUSE-01",
            "name": "Pausable Show",
            "venue": "Jaipur Convention",
            "category": "conference",
            "event_datetime": future_iso(days=7),
            "ticket_price": "1500.00",
            "seats_available": 25,
        },
        headers=admin_headers,
    ).json()
    assert event["is_booking_paused"] is False

    # Create one confirmed booking before pausing
    pre_order = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "tickets": 1, "accepted_cancellation_policy": True},
        headers=user_headers,
    ).json()
    pre_booking = client.post(
        "/api/payments/verify-and-book",
        json={
            "razorpay_order_id": pre_order["razorpay_order_id"],
            "razorpay_payment_id": "pay_test_pre_pause",
            "razorpay_signature": fake_gateway.sign_payment(
                pre_order["razorpay_order_id"], "pay_test_pre_pause"
            ),
        },
        headers=user_headers,
    ).json()

    # Non-admin cannot pause/resume
    assert (
        client.post(f"/api/events/{event['id']}/pause-booking", headers=user_headers).status_code
        == 403
    )
    assert (
        client.post(f"/api/events/{event['id']}/resume-booking", headers=user_headers).status_code
        == 403
    )

    # Admin pauses bookings
    paused = client.post(f"/api/events/{event['id']}/pause-booking", headers=admin_headers)
    assert paused.status_code == 200
    assert paused.json()["is_booking_paused"] is True

    # Event remains visible to users with is_booking_paused=True
    listed = client.get("/api/events", headers=user_headers).json()
    ev_listed = next(e for e in listed if e["id"] == event["id"])
    assert ev_listed["is_booking_paused"] is True

    # New order & direct booking blocked with 409
    blocked_order = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "tickets": 2, "accepted_cancellation_policy": True},
        headers=user_headers,
    )
    assert blocked_order.status_code == 409

    monkeypatch.setattr(settings, "REQUIRE_RAZORPAY_FOR_BOOKING", False)
    blocked_direct = client.post(
        f"/api/events/{event['id']}/book",
        json={"tickets": 2},
        headers=user_headers,
    )
    assert blocked_direct.status_code == 409

    # Existing booking can still be cancelled while bookings are paused
    cancel_ok = client.post(
        f"/api/bookings/{pre_booking['id']}/cancel", headers=user_headers
    )
    assert cancel_ok.status_code == 200

    # Admin resumes bookings
    resumed = client.post(f"/api/events/{event['id']}/resume-booking", headers=admin_headers)
    assert resumed.status_code == 200
    assert resumed.json()["is_booking_paused"] is False

    # Booking works again
    monkeypatch.setattr(settings, "REQUIRE_RAZORPAY_FOR_BOOKING", True)
    post_order = client.post(
        "/api/payments/create-order",
        json={"event_id": event["id"], "tickets": 2, "accepted_cancellation_policy": True},
        headers=user_headers,
    )
    assert post_order.status_code == 201
