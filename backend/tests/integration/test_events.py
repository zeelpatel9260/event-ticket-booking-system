from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.models.event import Event, EventSection
from tests.factories import future_iso, login_seeded_admin, past_iso, register_and_login_user


@pytest.mark.integration
def test_admin_creates_single_and_multi_section_events_and_non_admin_forbidden(
    client, db_session
):
    _, user_headers = register_and_login_user(client, email="fan@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    single_payload = {
        "event_code": "IND-CONF-01",
        "name": "India AI Summit",
        "venue": "Pragati Maidan, New Delhi",
        "category": "conference",
        "event_datetime": future_iso(days=10),
        "ticket_price": "1499.00",
        "seats_available": 150,
    }

    assert client.post("/api/events", json=single_payload).status_code == 401
    assert client.post("/api/events", json=single_payload, headers=user_headers).status_code == 403

    created_single = client.post("/api/events", json=single_payload, headers=admin_headers)
    assert created_single.status_code == 201
    s_data = created_single.json()
    assert s_data["currency"] == "INR"
    assert Decimal(s_data["ticket_price"]) == Decimal("1499.00")
    assert s_data["seats_available"] == 150
    assert len(s_data["sections"]) == 1
    assert s_data["sections"][0]["name"] == "General Admission"

    multi_payload = {
        "event_code": "IND-CONC-02",
        "name": "Arijit Singh Live",
        "venue": "DY Patil Stadium, Navi Mumbai",
        "category": "concert",
        "event_datetime": future_iso(days=20),
        "sections": [
            {
                "name": "VIP Lounge",
                "description": "Front-stage access with complimentary refreshments",
                "ticket_price": "4999.00",
                "seats_available": 40,
                "sort_order": 0,
            },
            {
                "name": "Gold Stand",
                "description": "Elevated seating with clear central view",
                "ticket_price": "2499.00",
                "seats_available": 100,
                "sort_order": 1,
            },
            {
                "name": "Silver Zone",
                "description": "Standard standing arena entry",
                "ticket_price": "999.00",
                "seats_available": 200,
                "sort_order": 2,
            },
        ],
    }
    created_multi = client.post("/api/events", json=multi_payload, headers=admin_headers)
    assert created_multi.status_code == 201
    m_data = created_multi.json()
    assert Decimal(m_data["ticket_price"]) == Decimal("999.00")
    assert m_data["seats_available"] == 340
    assert len(m_data["sections"]) == 3
    assert (
        m_data["sections"][0]["description"]
        == "Front-stage access with complimentary refreshments"
    )


@pytest.mark.integration
def test_duplicate_event_code_rejected_with_409(client, db_session):
    _, admin_headers = login_seeded_admin(client, db_session)
    payload = {
        "event_code": "UNQ-101",
        "name": "Bengaluru Comedy Night",
        "venue": "Koramangala Indoor Stadium",
        "category": "theatre",
        "event_datetime": future_iso(days=5),
        "ticket_price": "799.00",
        "seats_available": 80,
    }
    assert client.post("/api/events", json=payload, headers=admin_headers).status_code == 201

    dup = client.post(
        "/api/events",
        json={**payload, "name": "Different Event Same Code"},
        headers=admin_headers,
    )
    assert dup.status_code == 409


@pytest.mark.integration
def test_list_upcoming_events_excludes_past_and_soft_deleted(client, db_session):
    _, user_headers = register_and_login_user(client, email="viewer@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    assert client.get("/api/events").status_code == 401

    past_event = Event(
        event_code="PAST-01",
        name="Past Show",
        venue="Pune",
        category="concert",
        event_datetime=datetime.fromisoformat(past_iso(days=2)),
        currency="INR",
        ticket_price=Decimal("500.00"),
        seats_available=20,
    )
    db_session.add(past_event)
    db_session.flush()
    db_session.add(
        EventSection(
            event_id=past_event.id,
            name="General Admission",
            ticket_price=Decimal("500.00"),
            seats_available=20,
            sort_order=0,
        )
    )
    db_session.commit()
    del_resp = client.post(
        "/api/events",
        json={
            "event_code": "SOFTDEL-01",
            "name": "Soft Deleted Show",
            "venue": "Pune",
            "category": "concert",
            "event_datetime": future_iso(days=3),
            "ticket_price": "500.00",
            "seats_available": 20,
        },
        headers=admin_headers,
    )
    later = client.post(
        "/api/events",
        json={
            "event_code": "UP-02",
            "name": "Later Show",
            "venue": "Chennai",
            "category": "sports",
            "event_datetime": future_iso(days=15),
            "ticket_price": "1200.00",
            "seats_available": 50,
        },
        headers=admin_headers,
    )
    sooner = client.post(
        "/api/events",
        json={
            "event_code": "UP-01",
            "name": "Sooner Show",
            "venue": "Hyderabad",
            "category": "conference",
            "event_datetime": future_iso(days=4),
            "ticket_price": "800.00",
            "seats_available": 50,
        },
        headers=admin_headers,
    )
    assert later.status_code == 201 and sooner.status_code == 201

    soft_event = db_session.get(Event, del_resp.json()["id"])
    assert soft_event is not None
    soft_event.deleted_at = datetime.now(UTC)
    db_session.commit()

    listing = client.get("/api/events", headers=user_headers)
    assert listing.status_code == 200
    codes = [ev["event_code"] for ev in listing.json()]
    assert codes == ["UP-01", "UP-02"]


@pytest.mark.integration
def test_search_events_by_name_venue_category_date_and_inr_price_range(client, db_session):
    _, user_headers = register_and_login_user(client, email="searcher@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    client.post(
        "/api/events",
        json={
            "event_code": "SRCH-01",
            "name": "Coldplay Music of the Spheres",
            "venue": "Narendra Modi Stadium, Ahmedabad",
            "category": "concert",
            "event_datetime": future_iso(days=12),
            "sections": [
                {"name": "VIP Box", "ticket_price": "9500.00", "seats_available": 20},
                {"name": "Upper Tier", "ticket_price": "2500.00", "seats_available": 100},
            ],
        },
        headers=admin_headers,
    )
    client.post(
        "/api/events",
        json={
            "event_code": "SRCH-02",
            "name": "IPL Qualifier 1",
            "venue": "M Chinnaswamy Stadium, Bengaluru",
            "category": "sports",
            "event_datetime": future_iso(days=30),
            "ticket_price": "1800.00",
            "seats_available": 200,
        },
        headers=admin_headers,
    )

    by_name = client.get("/api/events/search?name=coldplay", headers=user_headers)
    assert by_name.status_code == 200
    assert [e["event_code"] for e in by_name.json()] == ["SRCH-01"]

    by_venue = client.get("/api/events/search?venue=ahmedabad", headers=user_headers)
    assert [e["event_code"] for e in by_venue.json()] == ["SRCH-01"]

    by_cat = client.get("/api/events/search?category=sports", headers=user_headers)
    assert [e["event_code"] for e in by_cat.json()] == ["SRCH-02"]

    by_price = client.get(
        "/api/events/search?min_price=8000&max_price=10000", headers=user_headers
    )
    assert [e["event_code"] for e in by_price.json()] == ["SRCH-01"]

    by_date = client.get(
        "/api/events/search",
        params={"start_date": future_iso(days=20), "end_date": future_iso(days=40)},
        headers=user_headers,
    )
    assert by_date.status_code == 200
    assert [e["event_code"] for e in by_date.json()] == ["SRCH-02"]


@pytest.mark.integration
def test_admin_updates_event_and_add_seats(client, db_session):
    _, user_headers = register_and_login_user(client, email="regular@example.in")
    _, admin_headers = login_seeded_admin(client, db_session)

    created = client.post(
        "/api/events",
        json={
            "event_code": "UPD-01",
            "name": "Diljit Tour",
            "venue": "JLN Stadium, Delhi",
            "category": "concert",
            "event_datetime": future_iso(days=8),
            "sections": [
                {"name": "Fan Pit", "ticket_price": "5999.00", "seats_available": 50},
                {"name": "Silver", "ticket_price": "1999.00", "seats_available": 100},
            ],
        },
        headers=admin_headers,
    )
    event_data = created.json()
    event_id = event_data["id"]
    silver_id = next(s["id"] for s in event_data["sections"] if s["name"] == "Silver")

    # Non-admin cannot update or add seats
    assert (
        client.put(
            f"/api/events/{event_id}", json={"name": "Hacked"}, headers=user_headers
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/events/{event_id}/add-seats",
            json={"seats": 10, "section_id": silver_id},
            headers=user_headers,
        ).status_code
        == 403
    )

    # Multi-section add-seats without section_id rejected
    missing_sec = client.post(
        f"/api/events/{event_id}/add-seats", json={"seats": 25}, headers=admin_headers
    )
    assert missing_sec.status_code == 400

    # Add 25 seats to Silver section
    added = client.post(
        f"/api/events/{event_id}/add-seats",
        json={"seats": 25, "section_id": silver_id},
        headers=admin_headers,
    )
    assert added.status_code == 200
    assert added.json()["seats_available"] == 175
    updated_silver = next(s for s in added.json()["sections"] if s["id"] == silver_id)
    assert updated_silver["seats_available"] == 125

    # Update event details, section description, & reorder sections
    updated = client.put(
        f"/api/events/{event_id}",
        json={
            "name": "Dil-Luminati Tour Delhi",
            "sections": [
                {
                    "id": silver_id,
                    "name": "Silver",
                    "description": "Upper deck seating",
                    "ticket_price": "1799.00",
                    "seats_available": 125,
                    "sort_order": 0,
                },
                {
                    "id": event_data["sections"][0]["id"],
                    "name": "Fan Pit",
                    "description": "Standing zone right by stage",
                    "ticket_price": "6499.00",
                    "seats_available": 50,
                    "sort_order": 1,
                },
            ],
        },
        headers=admin_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Dil-Luminati Tour Delhi"
    assert Decimal(updated.json()["ticket_price"]) == Decimal("1799.00")
    assert updated.json()["seats_available"] == 175
    assert [s["name"] for s in updated.json()["sections"]] == ["Silver", "Fan Pit"]
    assert updated.json()["sections"][0]["description"] == "Upper deck seating"


@pytest.mark.integration
def test_admin_cannot_create_or_update_event_with_past_datetime(client, db_session):
    _, admin_headers = login_seeded_admin(client, db_session)

    past_create = client.post(
        "/api/events",
        json={
            "event_code": "NO-PAST-01",
            "name": "Backdated Show",
            "venue": "Mumbai",
            "category": "concert",
            "event_datetime": past_iso(days=1),
            "ticket_price": "999.00",
            "seats_available": 50,
        },
        headers=admin_headers,
    )
    assert past_create.status_code == 400

    valid_create = client.post(
        "/api/events",
        json={
            "event_code": "NO-PAST-02",
            "name": "Upcoming Show",
            "venue": "Mumbai",
            "category": "concert",
            "event_datetime": future_iso(days=5),
            "ticket_price": "999.00",
            "seats_available": 50,
        },
        headers=admin_headers,
    )
    assert valid_create.status_code == 201
    event_id = valid_create.json()["id"]

    past_update = client.put(
        f"/api/events/{event_id}",
        json={"event_datetime": past_iso(days=1)},
        headers=admin_headers,
    )
    assert past_update.status_code == 400
