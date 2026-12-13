from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_returns_ok_and_inr():
    client = TestClient(app)
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "currency": "INR"}
