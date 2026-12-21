
import pytest
from pydantic import ValidationError

from app.schemas.cart import CartItemAdd, CartItemUpdate


def test_add_cart_item_defaults_quantity_to_one():
    item = CartItemAdd(dish_id="D0001")

    assert item.dish_id == "D0001"
    assert item.quantity == 1


def test_add_cart_item_strips_dish_id():
    item = CartItemAdd(dish_id=" D0001 ")

    assert item.dish_id == "D0001"


@pytest.mark.parametrize("quantity", [0, 21, -1])
def test_add_cart_item_rejects_invalid_quantity(quantity):
    with pytest.raises(ValidationError):
        CartItemAdd(dish_id="D0001", quantity=quantity)


def test_add_cart_item_rejects_empty_dish_id():
    with pytest.raises(ValidationError):
        CartItemAdd(dish_id="   ")


def test_update_cart_item_accepts_valid_quantity():
    item = CartItemUpdate(quantity=5)

    assert item.quantity == 5


@pytest.mark.parametrize("quantity", [0, 21, -1])
def test_update_cart_item_rejects_invalid_quantity(quantity):
    with pytest.raises(ValidationError):
        CartItemUpdate(quantity=quantity)


def test_cart_item_requests_reject_extra_fields():
    with pytest.raises(ValidationError):
        CartItemAdd(dish_id="D0001", unit_price=10)
