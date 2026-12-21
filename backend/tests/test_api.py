
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_restaurant_search():
    response = client.get("/api/restaurants?limit=5")

    assert response.status_code == 200
    assert len(response.json()) <= 5


def test_restaurant_details():
    response = client.get("/api/restaurants/R001")

    assert response.status_code == 200
    assert response.json()["id"] == "R001"


def test_restaurant_not_found():
    response = client.get("/api/restaurants/INVALID_ID")

    assert response.status_code == 404


def test_restaurant_menu():
    response = client.get("/api/restaurants/R001/menu")

    assert response.status_code == 200

    for dish in response.json():
        assert dish["restaurant_id"] == "R001"
        assert dish["is_available"] is True


def test_dish_search():
    response = client.get("/api/dishes?limit=5")

    assert response.status_code == 200
    assert len(response.json()) <= 5


def test_dish_details():
    response = client.get("/api/dishes/D0001")

    assert response.status_code == 200
    assert response.json()["id"] == "D0001"


def test_dish_not_found():
    response = client.get("/api/dishes/INVALID_ID")

    assert response.status_code == 404


def test_zero_spice_filter():
    response = client.get("/api/dishes?max_spice_level=0")

    assert response.status_code == 200

    for dish in response.json():
        assert dish["spice_level"] == 0


def test_invalid_spice_filter():
    response = client.get("/api/dishes?max_spice_level=6")

    assert response.status_code == 422


def test_invalid_veg_type():
    response = client.get("/api/dishes?veg_type=fish")

    assert response.status_code == 422
