
import random
from decimal import Decimal
from typing import Any

from fastapi import HTTPException

from app.repositories.dish_repository import get_dish_by_id
from app.repositories.order_repository import place_order_rpc
from app.repositories.restaurant_repository import get_restaurant_by_id
from app.repositories.user_repository import get_user_profile
from app.services.cart_service import get_user_cart
from app.services.dietary_service import get_dish_restriction_reasons


def checkout_user_cart(
    user_id: str,
    delivery_address: str | None,
    delivery_lat: float | None,
    delivery_lng: float | None,
    idempotency_key: str,
) -> dict[str, Any]:
    """Validate and atomically place the authenticated user's active cart."""
    profile = get_user_profile(user_id)

    address = delivery_address or profile.get("delivery_address")

    if not address:
        raise HTTPException(
            status_code=422,
            detail="A delivery address is required. Add one to your profile or checkout request.",
        )

    latitude = delivery_lat
    longitude = delivery_lng

    if latitude is None:
        latitude = profile.get("delivery_lat")

    if longitude is None:
        longitude = profile.get("delivery_lng")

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

    # Revalidate every item at checkout. Do not rely on earlier cart checks.
    for item in cart["items"]:
        dish = get_dish_by_id(item["dish_id"])

        if not dish:
            raise HTTPException(
                status_code=409,
                detail=f"Dish {item['dish_id']} is no longer available.",
            )

        if not dish.get("is_available", False):
            raise HTTPException(
                status_code=409,
                detail=f"{dish['name']} is currently unavailable.",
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

    # Randomize once. These exact values are persisted by the SQL function.
    prep_seconds = random.randint(75, 105)
    delivery_seconds = random.randint(60, 90)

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

    return {
        "order_id": result["order_id"],
        "reused": result.get("reused", False),
        "message": (
            "Your existing order was returned."
            if result.get("reused")
            else "Your order has been placed successfully."
        ),
    }
