
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint_returns_success():
    response = client.get("/api/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert data["service"] == "twiggy-genie-backend"
    assert "environment" in data


def test_unknown_endpoint_returns_404():
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
