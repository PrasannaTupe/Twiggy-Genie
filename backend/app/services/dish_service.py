
from typing import Any

from app.repositories.dish_repository import list_dishes
from app.repositories.user_repository import get_user_profile
from app.services.dietary_service import filter_dishes


DISH_FETCH_BATCH_SIZE = 100


def search_personalized_dishes(
    user_id: str,
    restaurant_id: str | None = None,
    veg_type: str | None = None,
    jain_friendly: bool | None = None,
    max_price: float | None = None,
    max_spice_level: int | None = None,
    min_rating: float | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """
    Search available dishes while respecting the user's saved restrictions.

    Pagination is applied after dietary filtering, not before it.
    """
    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    if offset < 0:
        raise ValueError("Offset cannot be negative.")

    profile = get_user_profile(user_id)

    matching_dishes: list[dict[str, Any]] = []
    database_offset = 0
    required_matches = offset + limit

    while len(matching_dishes) < required_matches:
        batch = list_dishes(
            restaurant_id=restaurant_id,
            veg_type=veg_type,
            jain_friendly=jain_friendly,
            max_price=max_price,
            max_spice_level=max_spice_level,
            min_rating=min_rating,
            available_only=True,
            limit=DISH_FETCH_BATCH_SIZE,
            offset=database_offset,
        )

        if not batch:
            break

        matching_dishes.extend(
            filter_dishes(batch, profile)
        )

        database_offset += len(batch)

        if len(batch) < DISH_FETCH_BATCH_SIZE:
            break

    return matching_dishes[offset:offset + limit]
