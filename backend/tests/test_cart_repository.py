
from types import SimpleNamespace
from unittest.mock import Mock
from decimal import Decimal
from app.repositories.cart_repository import (
    add_cart_item,
    get_active_cart,
    increment_cart_version,
)


def setup_mock_client():
    client = Mock()
    query = Mock()

    client.table.return_value = query

    query.select.return_value = query
    query.insert.return_value = query
    query.update.return_value = query
    query.delete.return_value = query
    query.eq.return_value = query
    query.maybe_single.return_value = query
    query.order.return_value = query

    return client, query


def test_get_active_cart():
    client, query = setup_mock_client()

    expected = {"id": "cart-123", "status": "active"}
    query.execute.return_value = SimpleNamespace(data=expected)

    result = get_active_cart("user-123", client)

    assert result == expected
    client.table.assert_called_once_with("carts")


def test_add_cart_item():
    client, query = setup_mock_client()

    expected = {
        "id": "item-123",
        "cart_id": "cart-123",
        "dish_id": "D0001",
        "quantity": 2,
        "unit_price": 150,
    }
    query.execute.return_value = SimpleNamespace(data=[expected])

    result = add_cart_item(
        cart_id="cart-123",
        dish_id="D0001",
        quantity=2,
        unit_price="150",
        client=client,
    )

    assert result == expected
    query.insert.assert_called_once_with({
        "cart_id": "cart-123",
        "dish_id": "D0001",
        "quantity": 2,
        "unit_price": "150",
    })


def test_increment_cart_version():
    client, query = setup_mock_client()

    existing_cart = {
        "id": "cart-123",
        "version": 3,
    }
    updated_cart = {
        "id": "cart-123",
        "version": 4,
    }

    query.execute.side_effect = [
        SimpleNamespace(data=existing_cart),
        SimpleNamespace(data=[updated_cart]),
    ]

    result = increment_cart_version("cart-123", client)

    assert result == updated_cart
