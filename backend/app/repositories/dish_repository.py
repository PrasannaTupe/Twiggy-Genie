
from typing import Any

from supabase import Client

from app.db.supabase import get_supabase_client


def get_dish_by_id(
    dish_id: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    """Retrieve one dish using its dataset ID."""
    db = client or get_supabase_client()

    response = (
        db.table("dishes")
        .select("*")
        .eq("id", dish_id)
        .limit(1)
        .execute()
    )

    return response.data[0] if response.data else None


def list_dishes(
    restaurant_id: str | None = None,
    veg_type: str | None = None,
    jain_friendly: bool | None = None,
    max_price: float | None = None,
    max_spice_level: int | None = None,
    min_rating: float | None = None,
    available_only: bool = True,
    limit: int = 50,
    offset: int = 0,
    client: Client | None = None,
) -> list[dict[str, Any]]:
    """Retrieve dishes with optional menu and dietary filters."""
    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    if offset < 0:
        raise ValueError("Offset cannot be negative.")

    if veg_type is not None and veg_type not in {"veg", "egg", "nonveg"}:
        raise ValueError("veg_type must be veg, egg, or nonveg.")

    if max_price is not None and max_price < 0:
        raise ValueError("Maximum price cannot be negative.")

    if max_spice_level is not None and not 0 <= max_spice_level <= 5:
        raise ValueError("Maximum spice level must be between 0 and 5.")

    if min_rating is not None and not 0 <= min_rating <= 5:
        raise ValueError("Minimum rating must be between 0 and 5.")

    db = client or get_supabase_client()

    query = db.table("dishes").select("*")

    if restaurant_id:
        query = query.eq("restaurant_id", restaurant_id)

    if veg_type:
        query = query.eq("veg_type", veg_type)

    if jain_friendly is not None:
        query = query.eq("jain_friendly", jain_friendly)

    if max_price is not None:
        query = query.lte("price", max_price)

    if max_spice_level is not None:
        query = query.lte("spice_level", max_spice_level)

    if min_rating is not None:
        query = query.gte("rating", min_rating)

    if available_only:
        query = query.eq("is_available", True)

    response = (
        query
        .order("rating", desc=True)
        .order("id")
        .range(offset, offset + limit - 1)
        .execute()
    )

    return response.data or []


def get_restaurant_menu(
    restaurant_id: str,
    client: Client | None = None,
) -> list[dict[str, Any]]:
    """Retrieve the available menu for one restaurant."""
    return list_dishes(
        restaurant_id=restaurant_id,
        available_only=True,
        limit=100,
        client=client,
    )
