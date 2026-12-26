
import math
from typing import Any

from fastapi import HTTPException
from postgrest.exceptions import APIError
import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.db.supabase import get_supabase_client

HIGH_VALUE_THRESHOLD = 2000.0
CONFIRMATION_TTL_MINUTES = 10


from app.repositories import order_repository
from app.repositories.cart_repository import get_cart_items
from app.repositories.dish_repository import get_dish_by_id
from app.repositories.order_repository import place_order_rpc
from app.repositories.restaurant_repository import (
    get_restaurant_by_id,
    list_restaurant_coordinates,
)
from app.repositories.user_repository import get_user_profile
from app.services.cart_service import get_user_cart
from app.services.dietary_service import get_dish_restriction_reasons


# Fixed demo delivery destination: central Pune.
DEMO_DELIVERY_LAT = 18.5204
DEMO_DELIVERY_LNG = 73.8567

MIN_DELIVERY_SECONDS = 5 * 60
MAX_DELIVERY_SECONDS = 15 * 60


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

    return 2 * earth_radius_km * math.asin(
        math.sqrt(min(1.0, max(0.0, value)))
    )


def _estimate_delivery_seconds(
    restaurant: dict[str, Any],
    all_restaurants: list[dict[str, Any]],
) -> int:
    """
    Estimate delivery duration using the restaurant's distance rank.

    All restaurants with valid coordinates receive a duration distributed
    between 5 and 15 minutes. Equal distances are resolved by restaurant ID.
    """
    distances: list[tuple[str, float]] = []

    for item in all_restaurants:
        lat = item.get("lat")
        lng = item.get("lng")
        restaurant_id = item.get("id")

        if lat is None or lng is None or not restaurant_id:
            continue

        try:
            lat = float(lat)
            lng = float(lng)
        except (TypeError, ValueError):
            continue

        if (
            not math.isfinite(lat)
            or not math.isfinite(lng)
            or not -90 <= lat <= 90
            or not -180 <= lng <= 180
        ):
            continue

        distance = _haversine_km(
            lat,
            lng,
            DEMO_DELIVERY_LAT,
            DEMO_DELIVERY_LNG,
        )

        distances.append((str(restaurant_id), distance))

    current_restaurant_id = str(restaurant.get("id", ""))

    if not distances or not current_restaurant_id:
        return 10 * 60

    # Sort by distance; restaurant ID breaks exact-distance ties.
    distances.sort(key=lambda item: (item[1], item[0]))

    restaurant_ids = [item[0] for item in distances]

    if current_restaurant_id not in restaurant_ids:
        return 10 * 60

    count = len(distances)

    if count == 1:
        return 10 * 60

    rank = restaurant_ids.index(current_restaurant_id)

    # Distribute restaurant ranks across the 5–15 minute range.
    fraction = rank / (count - 1)

    return round(
        MIN_DELIVERY_SECONDS
        + fraction * (MAX_DELIVERY_SECONDS - MIN_DELIVERY_SECONDS)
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

    # Preserve the address entered by the customer.
    address = delivery_address or profile.get("delivery_address")

    if not address:
        raise HTTPException(
            status_code=422,
            detail="A delivery address is required.",
        )

    # Demo simulation always uses the fixed Pune destination.
    latitude = DEMO_DELIVERY_LAT
    longitude = DEMO_DELIVERY_LNG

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

    # Revalidate dishes before checkout.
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
                    "message": (
                        f"{dish['name']} does not meet your "
                        "dietary requirements."
                    ),
                    "reasons": reasons,
                },
            )

        max_prep_minutes = max(
            max_prep_minutes,
            int(dish.get("prep_minutes") or 1),
        )

    prep_seconds = max(60, max_prep_minutes * 60)

    # Calculate delivery duration using the complete restaurant dataset.
    all_restaurants = list_restaurant_coordinates()

    delivery_seconds = _estimate_delivery_seconds(
        restaurant=restaurant,
        all_restaurants=all_restaurants,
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

        raise exc

    return {
        "order_id": result["order_id"],
        "reused": result.get("reused", False),
        "message": (
            "Your existing order was returned."
            if result.get("reused")
            else "Your order has been placed successfully."
        ),
    }


def _compute_cart_snapshot_hash(cart_id: str, items: list[dict[str, Any]]) -> str:
    canonical = sorted(
        (
            {
                "dish_id": str(i.get("dish_id")),
                "quantity": int(i.get("quantity", 1)),
            }
            for i in items
        ),
        key=lambda x: x["dish_id"],
    )
    payload = json.dumps({"cart_id": str(cart_id), "items": canonical}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def preview_user_order(
    user_id: str,
    delivery_address: str | None = None,
) -> dict[str, Any]:
    """Validate the active cart, persist a confirmation ID, and return the preview."""
    profile = get_user_profile(user_id)
    address = delivery_address or profile.get("delivery_address")
    if not address:
        raise HTTPException(status_code=422, detail="A delivery address is required.")

    cart = get_user_cart(user_id)
    if not cart or not cart.get("items"):
        raise HTTPException(status_code=409, detail="Your cart is empty.")

    restaurant = get_restaurant_by_id(cart["restaurant_id"])
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found.")
    if not restaurant.get("is_open", False):
        raise HTTPException(status_code=409, detail="This restaurant is closed.")

    cart_items = get_cart_items(cart["id"])
    if not cart_items:
        raise HTTPException(status_code=409, detail="Your cart is empty.")

    subtotal = 0.0
    max_prep_minutes = 1
    preview_items: list[dict[str, Any]] = []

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
        qty = int(item.get("quantity", 1))
        unit_price = float(dish.get("price", 0))
        line_total = round(unit_price * qty, 2)
        subtotal += line_total
        max_prep_minutes = max(max_prep_minutes, int(dish.get("prep_minutes") or 1))
        preview_items.append(
            {
                "dish_id": str(dish["id"]),
                "name": dish["name"],
                "quantity": qty,
                "unit_price": unit_price,
                "line_total": line_total,
            }
        )

    delivery_fee = 0.0
    total_amount = round(subtotal + delivery_fee, 2)
    is_high_value = total_amount > HIGH_VALUE_THRESHOLD
    confirmation_type = "high_value" if is_high_value else "standard"

    all_restaurants = list_restaurant_coordinates()
    delivery_seconds = _estimate_delivery_seconds(restaurant, all_restaurants)
    eta_minutes = max(1, round((max_prep_minutes * 60 + delivery_seconds) / 60))

    expires_at = datetime.now(timezone.utc) + timedelta(minutes=CONFIRMATION_TTL_MINUTES)
    snapshot_hash = _compute_cart_snapshot_hash(cart["id"], cart_items)

    supabase = get_supabase_client()
    insert_res = (
        supabase.table("order_confirmations")
        .insert(
            {
                "user_id": user_id,
                "cart_id": str(cart["id"]),
                "cart_version": int(cart.get("version", 1)),
                "cart_snapshot_hash": snapshot_hash,
                "total_amount": total_amount,
                "confirmation_type": confirmation_type,
                "expires_at": expires_at.isoformat(),
                "delivery_address_snapshot": address,
                "delivery_lat_snapshot": DEMO_DELIVERY_LAT,
                "delivery_lng_snapshot": DEMO_DELIVERY_LNG,
            }
        )
        .execute()
    )
    row = insert_res.data[0]

    return {
        "confirmation_id": str(row["id"]),
        "confirmation_type": confirmation_type,
        "requires_high_value_confirmation": is_high_value,
        "expires_at": row["expires_at"],
        "restaurant_id": str(restaurant["id"]),
        "restaurant_name": restaurant.get("name"),
        "delivery_address": address,
        "items": preview_items,
        "subtotal": round(subtotal, 2),
        "delivery_fee": delivery_fee,
        "total_amount": total_amount,
        "estimated_delivery_minutes": eta_minutes,
    }


def confirm_and_place_order(
    user_id: str,
    confirmation_id: str,
    high_value_confirmed: bool = False,
) -> dict[str, Any]:
    """Strictly require a valid, unexpired, unused confirmation_id owned by user_id."""
    try:
        conf_uuid = str(UUID(confirmation_id))
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Invalid confirmation_id format.") from exc

    supabase = get_supabase_client()
    res = (
        supabase.table("order_confirmations")
        .select("*")
        .eq("id", conf_uuid)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=403, detail="Confirmation ID not found for this user.")

    conf = res.data[0]
    if conf.get("used_at") is not None:
        raise HTTPException(status_code=409, detail="This confirmation ID has already been used.")

    expires_at = datetime.fromisoformat(str(conf["expires_at"]).replace("Z", "+00:00"))
    if datetime.now(timezone.utc) > expires_at:
        raise HTTPException(status_code=409, detail="Confirmation ID has expired. Please preview the order again.")

    if float(conf.get("total_amount", 0)) > HIGH_VALUE_THRESHOLD and not high_value_confirmed:
        raise HTTPException(
            status_code=422,
            detail="Orders above ₹2,000 require explicit high_value_confirmed=True.",
        )

    cart = get_user_cart(user_id)
    if not cart or str(cart["id"]) != str(conf["cart_id"]):
        raise HTTPException(status_code=409, detail="Cart changed since preview. Please preview again.")

    cart_items = get_cart_items(cart["id"])
    if _compute_cart_snapshot_hash(cart["id"], cart_items) != conf["cart_snapshot_hash"]:
        raise HTTPException(status_code=409, detail="Cart items changed since preview. Please preview again.")

    result = checkout_user_cart(
        user_id=user_id,
        delivery_address=conf.get("delivery_address_snapshot"),
        delivery_lat=conf.get("delivery_lat_snapshot"),
        delivery_lng=conf.get("delivery_lng_snapshot"),
        idempotency_key=f"conf:{conf_uuid}",
    )

    supabase.table("order_confirmations").update(
        {
            "used_at": datetime.now(timezone.utc).isoformat(),
            "order_id": str(result["order_id"]),
        }
    ).eq("id", conf_uuid).eq("user_id", user_id).execute()

    return result
