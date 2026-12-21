
import pytest

from app.services import dish_service


def make_dish(
    dish_id: str,
    veg_type: str = "veg",
    allergens: list[str] | None = None,
    allergen_data_status: str = "verified",
) -> dict:
    return {
        "id": dish_id,
        "restaurant_id": "R001",
        "name": f"Dish {dish_id}",
        "veg_type": veg_type,
        "jain_friendly": True,
        "allergens": allergens if allergens is not None else [],
        "allergen_data_status": allergen_data_status,
        "is_available": True,
        "price": 150,
        "spice_level": 0,
        "rating": 4.5,
    }


def setup_mocks(monkeypatch, dishes, profile):
    calls = []

    def mock_get_user_profile(user_id):
        assert user_id == "user_123"
        return profile

    def mock_list_dishes(**kwargs):
        calls.append(kwargs)

        start = kwargs["offset"]
        end = start + kwargs["limit"]

        return dishes[start:end]

    monkeypatch.setattr(
        dish_service,
        "get_user_profile",
        mock_get_user_profile,
    )
    monkeypatch.setattr(
        dish_service,
        "list_dishes",
        mock_list_dishes,
    )

    return calls


def test_personalized_search_returns_matching_dishes(monkeypatch):
    dishes = [
        make_dish("D0001", "veg"),
        make_dish("D0002", "nonveg"),
        make_dish("D0003", "veg"),
    ]

    profile = {
        "dietary_preferences": ["veg"],
        "allergens": [],
    }

    setup_mocks(monkeypatch, dishes, profile)

    result = dish_service.search_personalized_dishes(
        user_id="user_123",
    )

    assert [dish["id"] for dish in result] == [
        "D0001",
        "D0003",
    ]


def test_personalized_search_excludes_declared_allergens(monkeypatch):
    dishes = [
        make_dish("D0001", allergens=["peanut"]),
        make_dish("D0002", allergens=["dairy"]),
        make_dish("D0003", allergens=[]),
    ]

    profile = {
        "dietary_preferences": [],
        "allergens": ["peanut"],
    }

    setup_mocks(monkeypatch, dishes, profile)

    result = dish_service.search_personalized_dishes(
        user_id="user_123",
    )

    assert [dish["id"] for dish in result] == [
        "D0002",
        "D0003",
    ]


def test_personalized_search_excludes_unknown_allergen_data(
    monkeypatch,
):
    dishes = [
        make_dish(
            "D0001",
            allergens=[],
            allergen_data_status="unknown",
        ),
        make_dish(
            "D0002",
            allergens=["dairy"],
            allergen_data_status="verified",
        ),
    ]

    profile = {
        "dietary_preferences": [],
        "allergens": ["peanut"],
    }

    setup_mocks(monkeypatch, dishes, profile)

    result = dish_service.search_personalized_dishes(
        user_id="user_123",
    )

    assert [dish["id"] for dish in result] == ["D0002"]


def test_pagination_is_applied_after_dietary_filtering(monkeypatch):
    dishes = [
        make_dish("D0001", "veg"),
        make_dish("D0002", "nonveg"),
        make_dish("D0003", "veg"),
        make_dish("D0004", "veg"),
    ]

    profile = {
        "dietary_preferences": ["veg"],
        "allergens": [],
    }

    setup_mocks(monkeypatch, dishes, profile)

    result = dish_service.search_personalized_dishes(
        user_id="user_123",
        limit=2,
        offset=1,
    )

    assert [dish["id"] for dish in result] == [
        "D0003",
        "D0004",
    ]


def test_search_continues_beyond_first_database_batch(monkeypatch):
    dishes = [
        make_dish(f"D{i:04d}", "nonveg")
        for i in range(100)
    ] + [
        make_dish(f"D{i:04d}", "veg")
        for i in range(100, 120)
    ]

    profile = {
        "dietary_preferences": ["veg"],
        "allergens": [],
    }

    calls = setup_mocks(monkeypatch, dishes, profile)

    result = dish_service.search_personalized_dishes(
        user_id="user_123",
        limit=20,
    )

    assert len(result) == 20
    assert result[0]["id"] == "D0100"
    assert result[-1]["id"] == "D0119"

    assert [call["offset"] for call in calls] == [0, 100]


def test_search_forwards_catalogue_filters(monkeypatch):
    profile = {
        "dietary_preferences": [],
        "allergens": [],
    }

    calls = setup_mocks(monkeypatch, [], profile)

    dish_service.search_personalized_dishes(
        user_id="user_123",
        restaurant_id="R001",
        veg_type="veg",
        jain_friendly=True,
        max_price=250,
        max_spice_level=2,
        min_rating=4,
        limit=10,
    )

    assert len(calls) == 1

    call = calls[0]

    assert call["restaurant_id"] == "R001"
    assert call["veg_type"] == "veg"
    assert call["jain_friendly"] is True
    assert call["max_price"] == 250
    assert call["max_spice_level"] == 2
    assert call["min_rating"] == 4
    assert call["available_only"] is True


def test_invalid_limit_is_rejected():
    with pytest.raises(ValueError):
        dish_service.search_personalized_dishes(
            user_id="user_123",
            limit=101,
        )


def test_negative_offset_is_rejected():
    with pytest.raises(ValueError):
        dish_service.search_personalized_dishes(
            user_id="user_123",
            offset=-1,
        )
