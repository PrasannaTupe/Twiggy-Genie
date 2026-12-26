
from collections.abc import Mapping, Sequence
from typing import Any


# Dataset-supported dietary classifications.
DIETARY_RULES = {
    "veg": {"veg"},
    "vegetarian": {"veg"},
    "egg": {"veg", "egg"},
    "eggetarian": {"veg", "egg"},
    "nonveg": {"veg", "egg", "nonveg"},
    "non-vegetarian": {"veg", "egg", "nonveg"},
    "jain": {"veg"},
}

SUPPORTED_ALLERGENS = {
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
}


def _normalize(value: Any) -> str:
    """Normalize a preference or classification."""
    return str(value).strip().lower().replace(" ", "_")


def _get_profile_list(
    profile: Mapping[str, Any],
    field: str,
) -> list[str]:
    """Read and normalize a list of profile preferences."""
    values = profile.get(field, [])

    if not isinstance(values, list):
        return []

    return [
        _normalize(value)
        for value in values
        if value is not None and str(value).strip()
    ]


def get_dish_restriction_reasons(
    dish: Mapping[str, Any],
    profile: Mapping[str, Any],
) -> list[str]:
    """
    Return reasons why a dish cannot be recommended to a user.

    An empty list means the dish passes the supported restrictions.
    """
    reasons: list[str] = []

    # Dietary classification checks.
    dietary_preferences = _get_profile_list(
        profile,
        "dietary_preferences",
    )

    allowed_types = {"veg", "egg", "nonveg"}
    requires_jain = False

    for preference in dietary_preferences:
        if preference == "jain":
            requires_jain = True

        rule = DIETARY_RULES.get(preference)

        if rule is None:
            reasons.append(
                f"unsupported_dietary_preference:{preference}"
            )
            continue

        allowed_types.intersection_update(rule)

    dish_type = _normalize(dish.get("veg_type", ""))

    if dish_type not in allowed_types:
        reasons.append("dietary_classification_mismatch")

    # Jain classification is an additional restriction.
    if requires_jain and dish.get("jain_friendly") is not True:
        reasons.append("not_jain_friendly")

    # Allergen checks.
    user_allergens = set(
        _get_profile_list(profile, "allergens")
    )

    if user_allergens:
        unsupported_allergens = user_allergens - SUPPORTED_ALLERGENS

        for allergen in sorted(unsupported_allergens):
            reasons.append(f"unsupported_allergen:{allergen}")

        dish_status = _normalize(
            dish.get("allergen_data_status", "unknown")
        )

        # Unknown allergen information should not prevent cart addition.
        # Only verified allergen information can establish a match.
        if dish_status == "verified":
            dish_allergens = dish.get("allergens")

            if not isinstance(dish_allergens, list):
                reasons.append("allergen_data_invalid")
            else:
                normalized_dish_allergens = {
                    _normalize(allergen)
                    for allergen in dish_allergens
                    if allergen is not None
                }

                matching_allergens = (
                    user_allergens & normalized_dish_allergens
                )

                for allergen in sorted(matching_allergens):
                    reasons.append(f"allergen:{allergen}")

    return reasons


def is_dish_allowed(
    dish: Mapping[str, Any],
    profile: Mapping[str, Any],
) -> bool:
    """Return whether a dish satisfies the user's supported restrictions."""
    return not get_dish_restriction_reasons(dish, profile)


def filter_dishes(
    dishes: Sequence[Mapping[str, Any]],
    profile: Mapping[str, Any],
) -> list[Mapping[str, Any]]:
    """Filter dishes against the user's dietary restrictions."""
    return [
        dish
        for dish in dishes
        if is_dish_allowed(dish, profile)
    ]
