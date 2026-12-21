
import pytest

from app.repositories.restaurant_repository import (
    get_restaurant_by_id,
    list_restaurants,
)
from app.repositories.dish_repository import (
    get_dish_by_id,
    list_dishes,
    get_restaurant_menu,
)


def test_get_restaurant_by_id():
    restaurant = get_restaurant_by_id("R001")

    assert restaurant is not None
    assert restaurant["id"] == "R001"


def test_list_restaurants():
    restaurants = list_restaurants(limit=5)

    assert len(restaurants) <= 5
    assert all("id" in restaurant for restaurant in restaurants)


def test_get_dish_by_id():
    dish = get_dish_by_id("D0001")

    assert dish is not None
    assert dish["id"] == "D0001"


def test_list_dishes():
    dishes = list_dishes(limit=5)

    assert len(dishes) <= 5
    assert all(dish["is_available"] for dish in dishes)


def test_filter_dishes_by_zero_spice_level():
    dishes = list_dishes(max_spice_level=0)

    assert all(dish["spice_level"] == 0 for dish in dishes)


def test_get_restaurant_menu():
    menu = get_restaurant_menu("R001")

    assert all(dish["restaurant_id"] == "R001" for dish in menu)


def test_invalid_restaurant_limit():
    with pytest.raises(ValueError):
        list_restaurants(limit=0)


def test_invalid_spice_level():
    with pytest.raises(ValueError):
        list_dishes(max_spice_level=6)
