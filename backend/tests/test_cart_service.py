
from decimal import Decimal
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from app.services import cart_service


USER_ID = "user_test_123"
CART_ID = "cart_test_123"
RESTAURANT_ID = "R001"
DISH_ID = "D0001"
ITEM_ID = "00000000-0000-0000-0000-000000000001"


@pytest.fixture(autouse=True)
def mock_default_user_profile(monkeypatch):
    """Provide a neutral dietary profile for cart service tests."""
    monkeypatch.setattr(
        cart_service,
        "get_user_profile",
        lambda user_id: {
            "user_id": user_id,
            "dietary_preferences": [],
            "allergens": [],
        },
    )


def test_add_item_rejects_dietary_incompatible_dish(
    monkeypatch,
    sample_dish,
):
    dish = {
        **sample_dish,
        "veg_type": "nonveg",
        "allergen_data_status": "verified",
        "allergens": [],
    }

    monkeypatch.setattr(
        cart_service,
        "get_dish_by_id",
        lambda dish_id: dish,
    )

    monkeypatch.setattr(
        cart_service,
        "get_user_profile",
        lambda user_id: {
            "user_id": user_id,
            "dietary_preferences": ["veg"],
            "allergens": [],
        },
    )

    mutation_mock = Mock()

    monkeypatch.setattr(
        cart_service.cart_repository,
        "mutate_active_cart",
        mutation_mock,
    )

    with pytest.raises(HTTPException) as exc:
        cart_service.add_item_to_cart(USER_ID, DISH_ID)

    assert exc.value.status_code == 422
    mutation_mock.assert_not_called()

@pytest.fixture
def sample_cart():
    return {
        "id": CART_ID,
        "user_id": USER_ID,
        "restaurant_id": RESTAURANT_ID,
        "status": "active",
        "version": 3,
        "created_at": "2026-12-21T10:00:00+00:00",
        "updated_at": "2026-12-21T10:05:00+00:00",
    }


@pytest.fixture
def sample_dish():
    return {
        "id": DISH_ID,
        "restaurant_id": RESTAURANT_ID,
        "name": "Paneer Tikka",
        "price": "180.00",
        "is_available": True,
        "veg_type": "veg",
        "jain_friendly": False,
        "allergen_data_status": "verified",
        "allergens": [],
    }


@pytest.fixture
def sample_restaurant():
    return {
        "id": RESTAURANT_ID,
        "name": "Test Restaurant",
        "is_open": True,
    }


def setup_cart_response_mocks(
    monkeypatch,
    sample_cart,
    sample_dish,
    sample_restaurant,
    cart_items=None,
):
    monkeypatch.setattr(
        cart_service,
        "get_restaurant_by_id",
        lambda restaurant_id: sample_restaurant,
    )
    monkeypatch.setattr(
        cart_service,
        "get_dish_by_id",
        lambda dish_id: sample_dish,
    )
    monkeypatch.setattr(
        cart_service.cart_repository,
        "get_cart_items",
        lambda cart_id: cart_items or [],
    )
    monkeypatch.setattr(
        cart_service.cart_repository,
        "get_active_cart",
        lambda user_id: sample_cart,
    )


def setup_successful_mutation(monkeypatch):
    mutation_mock = Mock(return_value={"cart_id": CART_ID, "version": 3})

    monkeypatch.setattr(
        cart_service.cart_repository,
        "mutate_active_cart",
        mutation_mock,
    )

    return mutation_mock


def test_get_user_cart_returns_none_when_no_active_cart(monkeypatch):
    monkeypatch.setattr(
        cart_service.cart_repository,
        "get_active_cart",
        lambda user_id: None,
    )

    result = cart_service.get_user_cart(USER_ID)

    assert result is None


def test_get_user_cart_calculates_subtotal_correctly(
    monkeypatch,
    sample_cart,
    sample_dish,
    sample_restaurant,
):
    items = [
        {
            "id": "item_1",
            "cart_id": CART_ID,
            "dish_id": DISH_ID,
            "quantity": 2,
            "unit_price": "180.00",
        },
        {
            "id": "item_2",
            "cart_id": CART_ID,
            "dish_id": "D0002",
            "quantity": 1,
            "unit_price": "120.50",
        },
    ]

    monkeypatch.setattr(
        cart_service.cart_repository,
        "get_active_cart",
        lambda user_id: sample_cart,
    )
    monkeypatch.setattr(
        cart_service,
        "get_restaurant_by_id",
        lambda restaurant_id: sample_restaurant,
    )
    monkeypatch.setattr(
        cart_service,
        "get_dish_by_id",
        lambda dish_id: {
            "name": "Paneer Tikka" if dish_id == DISH_ID else "Dal Tadka"
        },
    )
    monkeypatch.setattr(
        cart_service.cart_repository,
        "get_cart_items",
        lambda cart_id: items,
    )

    result = cart_service.get_user_cart(USER_ID)

    assert result["restaurant_name"] == "Test Restaurant"
    assert len(result["items"]) == 2
    assert result["items"][0]["line_total"] == Decimal("360.00")
    assert result["subtotal"] == Decimal("480.50")


def test_add_item_creates_cart_when_none_exists(
    monkeypatch,
    sample_cart,
    sample_dish,
    sample_restaurant,
):
    setup_cart_response_mocks(
        monkeypatch,
        sample_cart,
        sample_dish,
        sample_restaurant,
    )

    mutation_mock = setup_successful_mutation(monkeypatch)

    result = cart_service.add_item_to_cart(USER_ID, DISH_ID, 2)

    mutation_mock.assert_called_once_with(
        user_id=USER_ID,
        action="add",
        dish_id=DISH_ID,
        item_id=None,
        quantity=2,
    )

    assert result["restaurant_id"] == RESTAURANT_ID


def test_add_same_dish_increases_existing_quantity(
    monkeypatch,
    sample_cart,
    sample_dish,
    sample_restaurant,
):
    setup_cart_response_mocks(
        monkeypatch,
        sample_cart,
        sample_dish,
        sample_restaurant,
    )

    mutation_mock = setup_successful_mutation(monkeypatch)

    result = cart_service.add_item_to_cart(USER_ID, DISH_ID, 3)

    mutation_mock.assert_called_once_with(
        user_id=USER_ID,
        action="add",
        dish_id=DISH_ID,
        item_id=None,
        quantity=3,
    )

    assert result["restaurant_id"] == RESTAURANT_ID


def test_add_item_rejects_unavailable_dish(monkeypatch):
    mutation_mock = Mock(
        side_effect=RuntimeError("Dish is unavailable.")
    )
    monkeypatch.setattr(
        cart_service.cart_repository,
        "mutate_active_cart",
        mutation_mock,
    )

    with pytest.raises(HTTPException) as exc:
        cart_service.add_item_to_cart(USER_ID, DISH_ID)

    assert exc.value.status_code == 409
    assert exc.value.detail == "This dish is currently unavailable."


def test_add_item_rejects_closed_restaurant(monkeypatch):
    mutation_mock = Mock(
        side_effect=RuntimeError("Restaurant is closed.")
    )
    monkeypatch.setattr(
        cart_service.cart_repository,
        "mutate_active_cart",
        mutation_mock,
    )

    with pytest.raises(HTTPException) as exc:
        cart_service.add_item_to_cart(USER_ID, DISH_ID)

    assert exc.value.status_code == 409
    assert exc.value.detail == "This restaurant is currently closed."


def test_add_item_rejects_different_restaurant(monkeypatch):
    mutation_mock = Mock(
        side_effect=RuntimeError(
            "Cart belongs to another restaurant."
        )
    )
    monkeypatch.setattr(
        cart_service.cart_repository,
        "mutate_active_cart",
        mutation_mock,
    )

    with pytest.raises(HTTPException) as exc:
        cart_service.add_item_to_cart(USER_ID, DISH_ID)

    assert exc.value.status_code == 409
    assert "another restaurant" in exc.value.detail


def test_add_item_rejects_quantity_above_limit():
    with pytest.raises(HTTPException) as exc:
        cart_service.add_item_to_cart(USER_ID, DISH_ID, 21)

    assert exc.value.status_code == 422


def test_add_item_rejects_existing_quantity_overflow(monkeypatch):
    mutation_mock = Mock(
        side_effect=RuntimeError(
            "A dish cannot have more than 20 units."
        )
    )
    monkeypatch.setattr(
        cart_service.cart_repository,
        "mutate_active_cart",
        mutation_mock,
    )

    with pytest.raises(HTTPException) as exc:
        cart_service.add_item_to_cart(USER_ID, DISH_ID, 2)

    assert exc.value.status_code == 422
    assert "20 units" in exc.value.detail


def test_update_item_rejects_invalid_quantity():
    mutation_mock = Mock()
    original = cart_service.cart_repository.mutate_active_cart

    try:
        cart_service.cart_repository.mutate_active_cart = mutation_mock

        with pytest.raises(HTTPException) as exc:
            cart_service.update_user_cart_item(
                USER_ID,
                ITEM_ID,
                21,
            )

        assert exc.value.status_code == 422
        mutation_mock.assert_not_called()
    finally:
        cart_service.cart_repository.mutate_active_cart = original


def test_update_item_uses_atomic_mutation(
    monkeypatch,
    sample_cart,
    sample_dish,
    sample_restaurant,
):
    setup_cart_response_mocks(
        monkeypatch,
        sample_cart,
        sample_dish,
        sample_restaurant,
    )

    mutation_mock = setup_successful_mutation(monkeypatch)

    result = cart_service.update_user_cart_item(
        USER_ID,
        ITEM_ID,
        4,
    )

    mutation_mock.assert_called_once_with(
        user_id=USER_ID,
        action="update",
        dish_id=None,
        item_id=ITEM_ID,
        quantity=4,
    )

    assert result["id"] == CART_ID


def test_remove_item_uses_atomic_mutation(
    monkeypatch,
    sample_cart,
    sample_dish,
    sample_restaurant,
):
    setup_cart_response_mocks(
        monkeypatch,
        sample_cart,
        sample_dish,
        sample_restaurant,
    )

    mutation_mock = setup_successful_mutation(monkeypatch)

    result = cart_service.remove_item_from_cart(
        USER_ID,
        ITEM_ID,
    )

    mutation_mock.assert_called_once_with(
        user_id=USER_ID,
        action="remove",
        dish_id=None,
        item_id=ITEM_ID,
        quantity=None,
    )

    assert result["id"] == CART_ID


def test_remove_item_rejects_missing_cart(monkeypatch):
    mutation_mock = Mock(
        side_effect=RuntimeError("Active cart not found.")
    )
    monkeypatch.setattr(
        cart_service.cart_repository,
        "mutate_active_cart",
        mutation_mock,
    )

    with pytest.raises(HTTPException) as exc:
        cart_service.remove_item_from_cart(USER_ID, ITEM_ID)

    assert exc.value.status_code == 404
    assert exc.value.detail == "Active cart not found."


def test_remove_item_rejects_missing_item(monkeypatch):
    mutation_mock = Mock(
        side_effect=RuntimeError("Cart item not found.")
    )
    monkeypatch.setattr(
        cart_service.cart_repository,
        "mutate_active_cart",
        mutation_mock,
    )

    with pytest.raises(HTTPException) as exc:
        cart_service.remove_item_from_cart(USER_ID, ITEM_ID)

    assert exc.value.status_code == 404
    assert exc.value.detail == "Cart item not found."


def test_clear_cart_uses_atomic_mutation(
    monkeypatch,
    sample_cart,
    sample_dish,
    sample_restaurant,
):
    setup_cart_response_mocks(
        monkeypatch,
        sample_cart,
        sample_dish,
        sample_restaurant,
    )

    mutation_mock = setup_successful_mutation(monkeypatch)

    result = cart_service.clear_user_cart(USER_ID)

    mutation_mock.assert_called_once_with(
        user_id=USER_ID,
        action="clear",
        dish_id=None,
        item_id=None,
        quantity=None,
    )

    assert result["id"] == CART_ID
