
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.auth import get_current_user
from app.api.routes import orders as orders_route
from app.config import settings
from app.main import create_app


USER_ID = "user_test_123"
ORDER_ID = UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, "order_simulator_enabled", False)

    application = create_app()
    application.dependency_overrides[get_current_user] = lambda: {
        "sub": USER_ID
    }

    with TestClient(application) as test_client:
        yield test_client

    application.dependency_overrides.clear()


def test_checkout_route(client, monkeypatch):
    monkeypatch.setattr(
        orders_route,
        "checkout_user_cart",
        lambda **kwargs: {
            "order_id": str(ORDER_ID),
            "reused": False,
            "message": "Your order has been placed successfully.",
        },
    )

    response = client.post(
        "/api/orders/checkout",
        json={
            "idempotency_key": "checkout-test-001",
            "delivery_address": "Test delivery address",
        },
    )

    assert response.status_code == 201
    assert response.json()["order_id"] == str(ORDER_ID)
    assert response.json()["reused"] is False


def test_order_history_route(client, monkeypatch):
    monkeypatch.setattr(
        orders_route,
        "get_user_order_history",
        lambda **kwargs: [
            {
                "id": str(ORDER_ID),
                "status": "placed",
                "total_amount": "250.00",
            }
        ],
    )

    response = client.get("/api/orders?limit=10&offset=0")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["status"] == "placed"

def test_order_details_route(client, monkeypatch):
    order_id = "00000000-0000-0000-0000-000000000001"

    order = {
        "id": order_id,
        "user_id": USER_ID,
        "cart_id": None,
        "restaurant_id": "R001",
        "status": "preparing",
        "subtotal": "250.00",
        "delivery_fee": "0.00",
        "total_amount": "250.00",
        "delivery_address": "Test delivery address",
        "delivery_lat": None,
        "delivery_lng": None,
        "estimated_delivery_minutes": 20,
        "payment_method": "cod",
        "payment_status": "pending",
        "items": [],
        "created_at": "2026-12-21T10:00:00+00:00",
        "updated_at": "2026-12-21T10:00:00+00:00",
    }

    monkeypatch.setattr(
        "app.api.routes.orders.get_user_order",
        lambda user_id, order_id: order,
    )

    response = client.get(f"/api/orders/{order_id}")

    assert response.status_code == 200
    assert response.json()["id"] == order_id
    assert response.json()["status"] == "preparing"


def test_cancel_order_route(client, monkeypatch):
    monkeypatch.setattr(
        orders_route,
        "cancel_user_order",
        lambda **kwargs: {
            "order_id": str(ORDER_ID),
            "status": "cancelled",
            "cancelled": True,
        },
    )

    response = client.post(f"/api/orders/{ORDER_ID}/cancel")

    assert response.status_code == 200
    assert response.json()["cancelled"] is True


def test_checkout_rejects_invalid_payload(client):
    response = client.post(
        "/api/orders/checkout",
        json={
            "idempotency_key": "x",
            "delivery_address": "",
        },
    )

    assert response.status_code == 422
