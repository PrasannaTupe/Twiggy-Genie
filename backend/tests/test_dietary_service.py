
import pytest

from app.services.dietary_service import (
    filter_dishes,
    get_dish_restriction_reasons,
    is_dish_allowed,
)


@pytest.fixture
def profile():
    return {
        "dietary_preferences": [],
        "allergens": [],
    }


@pytest.fixture
def dish():
    return {
        "id": "D0001",
        "veg_type": "veg",
        "jain_friendly": True,
        "allergens": ["dairy"],
        "allergen_data_status": "verified",
    }


def test_unrestricted_user_can_eat_verified_dish(dish, profile):
    assert is_dish_allowed(dish, profile)


def test_vegetarian_user_can_eat_vegetarian_dish(dish, profile):
    profile["dietary_preferences"] = ["veg"]

    assert is_dish_allowed(dish, profile)


def test_vegetarian_user_cannot_eat_egg_dish(dish, profile):
    profile["dietary_preferences"] = ["vegetarian"]
    dish["veg_type"] = "egg"

    assert not is_dish_allowed(dish, profile)


def test_vegetarian_user_cannot_eat_nonveg_dish(dish, profile):
    profile["dietary_preferences"] = ["veg"]
    dish["veg_type"] = "nonveg"

    assert not is_dish_allowed(dish, profile)


def test_eggetarian_user_can_eat_egg_dish(dish, profile):
    profile["dietary_preferences"] = ["egg"]
    dish["veg_type"] = "egg"

    assert is_dish_allowed(dish, profile)


def test_jain_user_requires_jain_friendly_dish(dish, profile):
    profile["dietary_preferences"] = ["jain"]

    assert is_dish_allowed(dish, profile)

    dish["jain_friendly"] = False

    assert not is_dish_allowed(dish, profile)


def test_allergen_match_blocks_dish(dish, profile):
    profile["allergens"] = ["dairy"]

    assert not is_dish_allowed(dish, profile)


def test_unrelated_allergen_does_not_block_dish(dish, profile):
    profile["allergens"] = ["peanut"]

    assert is_dish_allowed(dish, profile)


def test_allergen_matching_is_case_insensitive(dish, profile):
    profile["allergens"] = ["DAIRY"]
    dish["allergens"] = ["Dairy"]

    assert not is_dish_allowed(dish, profile)


def test_unknown_allergen_data_blocks_user_with_allergy(dish, profile):
    profile["allergens"] = ["peanut"]
    dish["allergens"] = []
    dish["allergen_data_status"] = "unknown"

    assert not is_dish_allowed(dish, profile)

    reasons = get_dish_restriction_reasons(dish, profile)
    assert "allergen_data_unknown" in reasons


def test_unknown_allergen_data_does_not_block_user_without_allergy(
    dish,
    profile,
):
    dish["allergens"] = []
    dish["allergen_data_status"] = "unknown"

    assert is_dish_allowed(dish, profile)


def test_verified_empty_allergen_list_passes_declared_allergy_check(
    dish,
    profile,
):
    profile["allergens"] = ["peanut"]
    dish["allergens"] = []
    dish["allergen_data_status"] = "verified"

    assert is_dish_allowed(dish, profile)


def test_matching_allergen_is_reported(dish, profile):
    profile["allergens"] = ["dairy"]

    reasons = get_dish_restriction_reasons(dish, profile)

    assert "allergen:dairy" in reasons


def test_unsupported_allergen_fails_closed(dish, profile):
    profile["allergens"] = ["sesame"]

    assert not is_dish_allowed(dish, profile)

    reasons = get_dish_restriction_reasons(dish, profile)
    assert "unsupported_allergen:sesame" in reasons


def test_invalid_allergen_data_fails_closed(dish, profile):
    profile["allergens"] = ["peanut"]
    dish["allergens"] = None

    assert not is_dish_allowed(dish, profile)

    reasons = get_dish_restriction_reasons(dish, profile)
    assert "allergen_data_invalid" in reasons


def test_unsupported_dietary_preference_fails_closed(dish, profile):
    profile["dietary_preferences"] = ["vegan"]

    assert not is_dish_allowed(dish, profile)

    reasons = get_dish_restriction_reasons(dish, profile)
    assert "unsupported_dietary_preference:vegan" in reasons


def test_multiple_restrictions_are_applied(dish, profile):
    profile["dietary_preferences"] = ["veg", "jain"]
    profile["allergens"] = ["peanut"]

    assert is_dish_allowed(dish, profile)

    dish["jain_friendly"] = False

    assert not is_dish_allowed(dish, profile)


def test_filter_dishes_returns_only_allowed_dishes(profile):
    dishes = [
        {
            "id": "D0001",
            "veg_type": "veg",
            "jain_friendly": True,
            "allergens": [],
            "allergen_data_status": "verified",
        },
        {
            "id": "D0002",
            "veg_type": "nonveg",
            "jain_friendly": False,
            "allergens": [],
            "allergen_data_status": "verified",
        },
        {
            "id": "D0003",
            "veg_type": "veg",
            "jain_friendly": True,
            "allergens": ["peanut"],
            "allergen_data_status": "verified",
        },
    ]

    profile["dietary_preferences"] = ["veg"]
    profile["allergens"] = ["peanut"]

    result = filter_dishes(dishes, profile)

    assert [item["id"] for item in result] == ["D0001"]


@pytest.mark.parametrize(
    "preference, expected",
    [
        ("veg", True),
        ("VEG", True),
        ("vegetarian", True),
        ("egg", True),
        ("nonveg", True),
    ],
)
def test_supported_preference_aliases(dish, profile, preference, expected):
    profile["dietary_preferences"] = [preference]

    assert is_dish_allowed(dish, profile) is expected
