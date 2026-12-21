
from decimal import Decimal
from typing import Any

from fastapi import HTTPException

from app.repositories import cart_repository
from app.repositories.dish_repository import get_dish_by_id
from app.repositories.restaurant_repository import get_restaurant_by_id


def _get_cart_response(cart: dict[str, Any]) -> dict[str, Any]:
    """Build a complete cart response with dish details and totals."""
    restaurant = get_restaurant_by_id(cart["restaurant_id"])

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Cart restaurant not found.",
        )

    cart_items = cart_repository.get_cart_items(cart["id"])

    items = []
    subtotal = Decimal("0.00")

    for item in cart_items:
        dish = get_dish_by_id(item["dish_id"])

        if not dish:
            raise HTTPException(
                status_code=500,
                detail="A dish in the cart could not be found.",
            )

        unit_price = Decimal(str(item["unit_price"]))
        line_total = unit_price * item["quantity"]
        subtotal += line_total

        items.append({
            "id": item["id"],
            "dish_id": item["dish_id"],
            "dish_name": dish["name"],
            "quantity": item["quantity"],
            "unit_price": unit_price,
            "line_total": line_total,
        })

    return {
        "id": cart["id"],
        "restaurant_id": cart["restaurant_id"],
        "restaurant_name": restaurant["name"],
        "status": cart["status"],
        "version": cart["version"],
        "items": items,
        "subtotal": subtotal,
        "created_at": cart["created_at"],
        "updated_at": cart["updated_at"],
    }


def _run_cart_mutation(
    user_id: str,
    action: str,
    dish_id: str | None = None,
    item_id: str | None = None,
    quantity: int | None = None,
) -> None:
    """Execute an atomic cart mutation and translate known database errors."""
    try:
        cart_repository.mutate_active_cart(
            user_id=user_id,
            action=action,
            dish_id=dish_id,
            item_id=item_id,
            quantity=quantity,
        )
    except Exception as exc:
        error_message = str(exc).lower()

        error_mappings = [
            ("dish or restaurant not found", 404, "Dish or restaurant not found."),
            ("dish is unavailable", 409, "This dish is currently unavailable."),
            ("restaurant is closed", 409, "This restaurant is currently closed."),
            (
                "cart belongs to another restaurant",
                409,
                (
                    "Your active cart contains dishes from another restaurant. "
                    "Clear your cart before ordering from a different restaurant."
                ),
            ),
            (
                "dish cannot have more than 20 units",
                422,
                "A dish cannot have more than 20 units in the cart.",
            ),
            (
                "quantity must be between 1 and 20",
                422,
                "Quantity must be between 1 and 20.",
            ),
            ("active cart not found", 404, "Active cart not found."),
            ("cart item not found", 404, "Cart item not found."),
        ]

        for keyword, status_code, detail in error_mappings:
            if keyword in error_message:
                raise HTTPException(
                    status_code=status_code,
                    detail=detail,
                ) from exc

        # Do not disguise unexpected database or infrastructure errors.
        raise


def get_user_cart(user_id: str) -> dict[str, Any] | None:
    """Return the user's active cart, or None if it does not exist."""
    cart = cart_repository.get_active_cart(user_id)

    if not cart:
        return None

    return _get_cart_response(cart)


def add_item_to_cart(
    user_id: str,
    dish_id: str,
    quantity: int = 1,
) -> dict[str, Any]:
    """Add a dish using an atomic database mutation."""
    if not 1 <= quantity <= 20:
        raise HTTPException(
            status_code=422,
            detail="Quantity must be between 1 and 20.",
        )

    _run_cart_mutation(
        user_id=user_id,
        action="add",
        dish_id=dish_id,
        quantity=quantity,
    )

    refreshed_cart = get_user_cart(user_id)

    if not refreshed_cart:
        raise HTTPException(
            status_code=500,
            detail="Cart could not be retrieved after updating.",
        )

    return refreshed_cart


def update_user_cart_item(
    user_id: str,
    item_id: str,
    quantity: int,
) -> dict[str, Any]:
    """Set an item's quantity using an atomic database mutation."""
    if not 1 <= quantity <= 20:
        raise HTTPException(
            status_code=422,
            detail="Quantity must be between 1 and 20.",
        )

    _run_cart_mutation(
        user_id=user_id,
        action="update",
        item_id=item_id,
        quantity=quantity,
    )

    refreshed_cart = get_user_cart(user_id)

    if not refreshed_cart:
        raise HTTPException(
            status_code=500,
            detail="Cart could not be retrieved after updating.",
        )

    return refreshed_cart


def remove_item_from_cart(
    user_id: str,
    item_id: str,
) -> dict[str, Any]:
    """Remove an item using an atomic database mutation."""
    _run_cart_mutation(
        user_id=user_id,
        action="remove",
        item_id=item_id,
    )

    refreshed_cart = get_user_cart(user_id)

    if not refreshed_cart:
        raise HTTPException(
            status_code=500,
            detail="Cart could not be retrieved after updating.",
        )

    return refreshed_cart


def clear_user_cart(user_id: str) -> dict[str, Any]:
    """Clear the active cart using an atomic database mutation."""
    _run_cart_mutation(
        user_id=user_id,
        action="clear",
    )

    refreshed_cart = get_user_cart(user_id)

    if not refreshed_cart:
        raise HTTPException(
            status_code=500,
            detail="Cart could not be retrieved after clearing.",
        )

    return refreshed_cart
