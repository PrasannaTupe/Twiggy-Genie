
import math
from typing import Any

from fastapi import HTTPException

from app.repositories import order_repository
from app.repositories.cart_repository import get_cart_items
from app.repositories.dish_repository import get_dish_by_id
from app.repositories.order_repository import place_order_rpc
from app.repositories.restaurant_repository import get_restaurant_by_id
from app.repositories.user_repository import get_user_profile
from app.services.cart_service import get_user_cart
from app.services.dietary_service import get_dish_restriction_reasons
from postgrest.exceptions import APIError

def _haversine_km(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
) -> float:
    """Calculate straight-line distance between two coordinates."""
    earth_radius_km = 6371.0

    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lng = math.radians(lng2 - lng1)

    value = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad)
        * math.cos(lat2_rad)
        * math.sin(delta_lng / 2) ** 2
    )

    return 2 * earth_radius_km * math.asin(math.sqrt(value))


def _estimate_delivery_seconds(
    restaurant: dict[str, Any],
    delivery_lat: float | None,
    delivery_lng: float | None,
) -> int:
    """
    Estimate travel time without claiming live routing or traffic data.

    Uses a conservative assumed urban speed and a small handling buffer.
    Falls back to 15 minutes if coordinates are unavailable.
    """
    restaurant_lat = restaurant.get("lat")
    restaurant_lng = restaurant.get("lng")

    if (
        delivery_lat is None
        or delivery_lng is None
        or restaurant_lat is None
        or restaurant_lng is None
    ):
        return 15 * 60

    distance_km = _haversine_km(
        float(restaurant_lat),
        float(restaurant_lng),
        float(delivery_lat),
        float(delivery_lng),
    )

    assumed_speed_kmh = 20.0
    handling_buffer_seconds = 5 * 60

    travel_seconds = (distance_km / assumed_speed_kmh) * 3600

    return max(
        5 * 60,
        math.ceil(travel_seconds + handling_buffer_seconds),
    )


def checkout_user_cart(
    user_id: str,
    delivery_address: str | None,
    delivery_lat: float | None,
    delivery_lng: float | None,
    idempotency_key: str,
) -> dict[str, Any]:
    """Validate and atomically place the authenticated user's active cart."""

    # A retry must work even after the original checkout consumed the cart.
    existing_order = order_repository.get_order_by_idempotency_key(
        user_id=user_id,
        idempotency_key=idempotency_key,
    )

    if existing_order:
        return {
            "order_id": existing_order["id"],
            "reused": True,
            "message": "Your existing order was returned.",
        }

    profile = get_user_profile(user_id)

    address = delivery_address or profile.get("delivery_address")

    if not address:
        raise HTTPException(
            status_code=422,
            detail="A delivery address is required.",
        )

    if (delivery_lat is None) != (delivery_lng is None):
        raise HTTPException(
            status_code=422,
            detail="Both delivery latitude and longitude must be provided together.",
        )

    if delivery_lat is not None and delivery_lng is not None:
        latitude = delivery_lat
        longitude = delivery_lng
    else:
        latitude = profile.get("delivery_lat")
        longitude = profile.get("delivery_lng")

    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=422,
            detail="Saved delivery coordinates are incomplete. Please update your profile.",
        )

    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=422,
            detail="Both delivery latitude and longitude must be provided together.",
        )

    cart = get_user_cart(user_id)

    if not cart or not cart["items"]:
        raise HTTPException(status_code=409, detail="Your cart is empty.")

    restaurant = get_restaurant_by_id(cart["restaurant_id"])

    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found.")

    if not restaurant.get("is_open", False):
        raise HTTPException(status_code=409, detail="This restaurant is closed.")

    cart_items = get_cart_items(cart["id"])

    if not cart_items:
        raise HTTPException(status_code=409, detail="Your cart is empty.")

    max_prep_minutes = 1

    # Revalidate dishes for a useful pre-checkout error.
    # The SQL transaction repeats the authoritative checks.
    for item in cart_items:
        dish = get_dish_by_id(item["dish_id"])

        if not dish or not dish.get("is_available", False):
            raise HTTPException(
                status_code=409,
                detail=f"Dish {item['dish_id']} is no longer available.",
            )

        reasons = get_dish_restriction_reasons(dish, profile)

        if reasons:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": f"{dish['name']} does not meet your dietary requirements.",
                    "reasons": reasons,
                },
            )

        max_prep_minutes = max(
            max_prep_minutes,
            int(dish.get("prep_minutes") or 1),
        )

    prep_seconds = max(60, max_prep_minutes * 60)

    delivery_seconds = _estimate_delivery_seconds(
        restaurant=restaurant,
        delivery_lat=latitude,
        delivery_lng=longitude,
    )

    try:
        result = place_order_rpc(
            user_id=user_id,
            idempotency_key=idempotency_key,
            delivery_address=address,
            delivery_lat=latitude,
            delivery_lng=longitude,
            delivery_fee=0,
            prep_seconds=prep_seconds,
            delivery_seconds=delivery_seconds,
        )
    except APIError as exc:
        error_data = exc.args[0] if exc.args else None

        if isinstance(error_data, dict):
            error_message = str(error_data.get("message", ""))
        else:
            error_message = str(getattr(exc, "message", exc))

        if "restaurant is closed" in error_message.lower():
            restaurant_name = restaurant.get("name") or "This restaurant"
            opening_hours = restaurant.get("open_hours")

            detail = f"{restaurant_name} is currently closed."

            if opening_hours:
                detail += f" Its opening hours are {opening_hours}."

            detail += " Please try again during its opening hours."

            raise HTTPException(
                status_code=409,
                detail=detail,
            ) from exc

    raise

    return {
        "order_id": result["order_id"],
        "reused": result.get("reused", False),
        "message": (
            "Your existing order was returned."
            if result.get("reused")
            else "Your order has been placed successfully."
        ),
    }
