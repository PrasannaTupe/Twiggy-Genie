from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from supabase import Client

from app.db.supabase import get_supabase_client


def mutate_active_cart(
    user_id: str,
    action: str,
    dish_id: str | None = None,
    item_id: str | None = None,
    quantity: int | None = None,
    client: Client | None = None,
) -> dict[str, Any]:
    """Perform an atomic cart mutation through PostgreSQL."""
    db = client or get_supabase_client()

    response = db.rpc(
        "mutate_active_cart",
        {
            "p_user_id": user_id,
            "p_action": action,
            "p_dish_id": dish_id,
            "p_item_id": item_id,
            "p_quantity": quantity,
        },
    ).execute()

    if not response.data:
        raise RuntimeError("Cart mutation failed.")

    return response.data


def get_active_cart(
    user_id: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    """Retrieve the user's active cart, if one exists."""
    db = client or get_supabase_client()

    response = (
        db.table("carts")
        .select("*")
        .eq("user_id", user_id)
        .eq("status", "active")
        .maybe_single()
        .execute()
    )

    return response.data if response is not None else None


def create_active_cart(
    user_id: str,
    restaurant_id: str,
    client: Client | None = None,
) -> dict[str, Any]:
    """Create an active cart for a user."""
    db = client or get_supabase_client()

    response = (
        db.table("carts")
        .insert({
            "user_id": user_id,
            "restaurant_id": restaurant_id,
            "status": "active",
        })
        .execute()
    )

    if not response.data:
        raise RuntimeError("Failed to create active cart.")

    return response.data[0]


def get_cart_by_id(
    cart_id: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    """Retrieve a cart by its ID."""
    db = client or get_supabase_client()

    response = (
        db.table("carts")
        .select("*")
        .eq("id", cart_id)
        .maybe_single()
        .execute()
    )

    return response.data if response is not None else None


def get_cart_items(
    cart_id: str,
    client: Client | None = None,
) -> list[dict[str, Any]]:
    """Retrieve all items belonging to a cart."""
    db = client or get_supabase_client()

    response = (
        db.table("cart_items")
        .select("*")
        .eq("cart_id", cart_id)
        .order("created_at")
        .execute()
    )

    return response.data or []


def get_cart_item(
    cart_id: str,
    dish_id: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    """Find a dish already present in a cart."""
    db = client or get_supabase_client()

    response = (
        db.table("cart_items")
        .select("*")
        .eq("cart_id", cart_id)
        .eq("dish_id", dish_id)
        .maybe_single()
        .execute()
    )

    return response.data if response is not None else None



def add_cart_item(
    cart_id: str,
    dish_id: str,
    quantity: int,
    unit_price: Decimal,
    client: Client | None = None,
) -> dict[str, Any]:
    """Insert a new item into a cart using precise currency values."""
    db = client or get_supabase_client()

    response = (
        db.table("cart_items")
        .insert({
            "cart_id": cart_id,
            "dish_id": dish_id,
            "quantity": quantity,
            "unit_price": str(unit_price),
        })
        .execute()
    )

    if not response.data:
        raise RuntimeError("Failed to add item to cart.")

    return response.data[0]



def update_cart_item(
    cart_id: str,
    item_id: str,
    quantity: int,
    client: Client | None = None,
) -> dict[str, Any] | None:
    """Update an item's quantity within the specified cart."""
    db = client or get_supabase_client()

    response = (
        db.table("cart_items")
        .update({
            "quantity": quantity,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        .eq("id", item_id)
        .eq("cart_id", cart_id)
        .execute()
    )

    return response.data[0] if response.data else None


def delete_cart_item(
    cart_id: str,
    item_id: str,
    client: Client | None = None,
) -> bool:
    """Delete an item only if it belongs to the specified cart."""
    db = client or get_supabase_client()

    response = (
        db.table("cart_items")
        .delete()
        .eq("id", item_id)
        .eq("cart_id", cart_id)
        .execute()
    )

    return bool(response.data)


def clear_cart_items(
    cart_id: str,
    client: Client | None = None,
) -> int:
    """Remove all items from a cart without deleting the cart itself."""
    db = client or get_supabase_client()

    response = (
        db.table("cart_items")
        .delete()
        .eq("cart_id", cart_id)
        .execute()
    )

    return len(response.data or [])


def increment_cart_version(
    cart_id: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    """Increment the cart version and update its timestamp."""
    db = client or get_supabase_client()

    cart = get_cart_by_id(cart_id, db)
    if not cart:
        return None

    response = (
        db.table("carts")
        .update({
            "version": cart["version"] + 1,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        })
        .eq("id", cart_id)
        .eq("version", cart["version"])
        .execute()
    )

    return response.data[0] if response.data else None
