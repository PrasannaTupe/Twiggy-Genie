
import asyncio
import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.repositories.restaurant_repository import (
    get_restaurant_by_id,
    list_restaurants,
)
from app.repositories.user_repository import get_user_profile
from app.services.cart_service import (
    add_item_to_cart,
    clear_user_cart,
    get_user_cart,
    remove_item_from_cart,
    update_user_cart_item,
)
from app.services.dish_service import search_personalized_dishes
from app.services.order_service import (
    cancel_user_order,
    get_user_order,
    get_user_order_history,
)
from app.services.checkout_service import (
    checkout_user_cart,
    confirm_and_place_order,
    preview_user_order,
)



logger = logging.getLogger(__name__)


# -------------------------------------------------------------------
# Argument contracts
# -------------------------------------------------------------------


class ToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SearchRestaurantsArgs(ToolArguments):
    city: str | None = None
    cuisine: str | None = None
    is_open: bool | None = None
    min_rating: float | None = Field(default=None, ge=0, le=5)
    price_band: int | None = Field(default=None, ge=1, le=4)
    limit: int = Field(default=10, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class RestaurantDetailsArgs(ToolArguments):
    restaurant_id: str = Field(min_length=1)


class SearchDishesArgs(ToolArguments):
    restaurant_id: str | None = None
    veg_type: Literal["veg", "egg", "nonveg"] | None = None
    jain_friendly: bool | None = None
    max_price: float | None = Field(default=None, ge=0)
    max_spice_level: int | None = Field(default=None, ge=0, le=5)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    limit: int = Field(default=10, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class RestaurantMenuArgs(ToolArguments):
    restaurant_id: str = Field(min_length=1)
    veg_type: Literal["veg", "egg", "nonveg"] | None = None
    jain_friendly: bool | None = None
    max_price: float | None = Field(default=None, ge=0)
    max_spice_level: int | None = Field(default=None, ge=0, le=5)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    limit: int = Field(default=50, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class AddCartItemArgs(ToolArguments):
    dish_id: str = Field(min_length=1)
    quantity: int = Field(default=1, ge=1, le=20)


class UpdateCartItemArgs(ToolArguments):
    item_id: UUID
    quantity: int = Field(ge=1, le=20)


class RemoveCartItemArgs(ToolArguments):
    item_id: UUID


class OrderDetailsArgs(ToolArguments):
    order_id: UUID


class OrderHistoryArgs(ToolArguments):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)

class CheckoutArgs(ToolArguments):
    delivery_address: str | None = Field(
        default=None,
        min_length=3,
        max_length=1000,
    )
    delivery_lat: float | None = Field(
        default=None,
        ge=-90,
        le=90,
    )
    delivery_lng: float | None = Field(
        default=None,
        ge=-180,
        le=180,
    )

class PreviewOrderArgs(ToolArguments):
    delivery_address: str | None = Field(
        default=None,
        min_length=3,
        max_length=1000,
    )


class PlaceOrderArgs(ToolArguments):
    confirmation_id: str = Field(min_length=1)
    high_value_confirmed: bool = False

# -------------------------------------------------------------------
# JSON-compatible result conversion
# -------------------------------------------------------------------


def _to_json_compatible(value: Any) -> Any:
    """Convert service results into values safe for JSON tool responses."""

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, (UUID,)):
        return str(value)

    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, dict):
        return {
            str(key): _to_json_compatible(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_to_json_compatible(item) for item in value]

    return value


# -------------------------------------------------------------------
# Restaurant and dish tool implementations
# -------------------------------------------------------------------


def _search_restaurants(
    args: SearchRestaurantsArgs,
) -> list[dict[str, Any]]:
    return list_restaurants(
        city=args.city,
        cuisine=args.cuisine,
        is_open=args.is_open,
        min_rating=args.min_rating,
        price_band=args.price_band,
        limit=args.limit,
        offset=args.offset,
    )


def _get_restaurant_details(
    args: RestaurantDetailsArgs,
) -> dict[str, Any]:
    restaurant = get_restaurant_by_id(args.restaurant_id)

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found.",
        )

    return restaurant


def _search_dishes(
    args: SearchDishesArgs,
    user_id: str,
) -> list[dict[str, Any]]:
    return search_personalized_dishes(
        user_id=user_id,
        restaurant_id=args.restaurant_id,
        veg_type=args.veg_type,
        jain_friendly=args.jain_friendly,
        max_price=args.max_price,
        max_spice_level=args.max_spice_level,
        min_rating=args.min_rating,
        limit=args.limit,
        offset=args.offset,
    )


def _get_restaurant_menu(
    args: RestaurantMenuArgs,
    user_id: str,
) -> list[dict[str, Any]]:
    restaurant = get_restaurant_by_id(args.restaurant_id)

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found.",
        )

    return search_personalized_dishes(
        user_id=user_id,
        restaurant_id=args.restaurant_id,
        veg_type=args.veg_type,
        jain_friendly=args.jain_friendly,
        max_price=args.max_price,
        max_spice_level=args.max_spice_level,
        min_rating=args.min_rating,
        limit=args.limit,
        offset=args.offset,
    )


# -------------------------------------------------------------------
# Cart tool implementations
# -------------------------------------------------------------------


def _get_cart(args: ToolArguments, user_id: str):
    cart = get_user_cart(user_id)

    if cart is None:
        return {
            "cart_exists": False,
            "message": "You do not currently have an active cart.",
        }

    return {
        "cart_exists": True,
        "cart": cart,
    }


def _add_cart_item(
    args: AddCartItemArgs,
    user_id: str,
) -> dict[str, Any]:
    return add_item_to_cart(
        user_id=user_id,
        dish_id=args.dish_id,
        quantity=args.quantity,
    )


def _update_cart_item(
    args: UpdateCartItemArgs,
    user_id: str,
) -> dict[str, Any]:
    return update_user_cart_item(
        user_id=user_id,
        item_id=str(args.item_id),
        quantity=args.quantity,
    )


def _remove_cart_item(
    args: RemoveCartItemArgs,
    user_id: str,
) -> dict[str, Any]:
    return remove_item_from_cart(
        user_id=user_id,
        item_id=str(args.item_id),
    )


def _clear_cart(args: ToolArguments, user_id: str):
    return clear_user_cart(user_id)


def _review_checkout(args: ToolArguments, user_id: str):
    """
    Return a read-only checkout summary.

    This does not place an order or establish checkout confirmation.
    Final validation is still performed by checkout_service.
    """

    cart = get_user_cart(user_id)

    if cart is None:
        raise HTTPException(
            status_code=404,
            detail="You do not have an active cart.",
        )

    if not cart["items"]:
        raise HTTPException(
            status_code=422,
            detail="Your cart is empty.",
        )

    profile = get_user_profile(user_id) or {}
    delivery_address = profile.get("delivery_address")

    return {
        "cart_id": cart["id"],
        "cart_version": cart["version"],
        "restaurant_id": cart["restaurant_id"],
        "restaurant_name": cart["restaurant_name"],
        "items": cart["items"],
        "subtotal": cart["subtotal"],
        "delivery_fee": Decimal("0.00"),
        "total_amount": cart["subtotal"],
        "delivery_address": delivery_address,
        "delivery_address_required": not bool(delivery_address),
        "ready_for_confirmation": bool(delivery_address),
        "message": (
            "Review the items, quantities, prices and delivery address. "
            "This is a checkout preview only; no order has been placed."
        ),
    }


# -------------------------------------------------------------------
# Order tool implementations
# -------------------------------------------------------------------


def _get_order(
    args: OrderDetailsArgs,
    user_id: str,
) -> dict[str, Any]:
    return get_user_order(
        user_id=user_id,
        order_id=args.order_id,
    )


def _get_order_history(
    args: OrderHistoryArgs,
    user_id: str,
) -> list[dict[str, Any]]:
    return get_user_order_history(
        user_id=user_id,
        limit=args.limit,
        offset=args.offset,
    )


def _cancel_order(
    args: OrderDetailsArgs,
    user_id: str,
) -> dict[str, Any]:
    return cancel_user_order(
        user_id=user_id,
        order_id=args.order_id,
    )


def _checkout(
    args: CheckoutArgs,
    user_id: str,
) -> dict[str, Any]:
    """Place an order for the authenticated user."""

    return checkout_user_cart(
        user_id=user_id,
        delivery_address=args.delivery_address,
        delivery_lat=args.delivery_lat,
        delivery_lng=args.delivery_lng,
        idempotency_key=str(uuid4()),
    )

def _preview_order(
    args: PreviewOrderArgs,
    user_id: str,
) -> dict[str, Any]:
    return preview_user_order(
        user_id=user_id,
        delivery_address=args.delivery_address,
    )


def _place_order(
    args: PlaceOrderArgs,
    user_id: str,
) -> dict[str, Any]:
    return confirm_and_place_order(
        user_id=user_id,
        confirmation_id=args.confirmation_id,
        high_value_confirmed=args.high_value_confirmed,
    )
# -------------------------------------------------------------------
# Allowlisted shared AI tool registry
# -------------------------------------------------------------------


TOOL_REGISTRY = {
    # Restaurant tools

    "search_restaurants": {
        "description": (
            "Search restaurants using city, cuisine, open status, "
            "minimum rating and price band filters."
        ),
        "schema": SearchRestaurantsArgs,
        "handler": _search_restaurants,
        "requires_user": False,
    },

    "get_restaurant_details": {
        "description": (
            "Get the details of one restaurant using its restaurant ID."
        ),
        "schema": RestaurantDetailsArgs,
        "handler": _get_restaurant_details,
        "requires_user": False,
    },

    # Dish tools

    "search_dishes": {
        "description": (
            "Search available dishes while automatically applying "
            "the authenticated user's saved dietary and allergen restrictions."
        ),
        "schema": SearchDishesArgs,
        "handler": _search_dishes,
        "requires_user": True,
    },

    "get_restaurant_menu": {
        "description": (
            "Get a restaurant's available menu, filtered by the "
            "authenticated user's saved dietary and allergen restrictions."
        ),
        "schema": RestaurantMenuArgs,
        "handler": _get_restaurant_menu,
        "requires_user": True,
    },

    # Cart tools

    "get_cart": {
        "description": (
            "View the authenticated user's active cart, including restaurant, "
            "dish names, quantities, prices and subtotal."
        ),
        "schema": ToolArguments,
        "handler": _get_cart,
        "requires_user": True,
    },

    "add_to_cart": {
        "description": (
            "Add a dish to the authenticated user's active cart. "
            "Provide the dish ID and quantity. Dietary and availability "
            "checks are performed by the existing cart service."
        ),
        "schema": AddCartItemArgs,
        "handler": _add_cart_item,
        "requires_user": True,
    },

    "update_cart_item": {
        "description": (
            "Change the quantity of an existing cart item using its cart "
            "item ID. Quantity must be between 1 and 20."
        ),
        "schema": UpdateCartItemArgs,
        "handler": _update_cart_item,
        "requires_user": True,
    },

    "remove_from_cart": {
        "description": (
            "Remove an item from the authenticated user's active cart "
            "using its cart item ID."
        ),
        "schema": RemoveCartItemArgs,
        "handler": _remove_cart_item,
        "requires_user": True,
    },

    "clear_cart": {
        "description": (
            "Remove all items from the authenticated user's active cart."
        ),
        "schema": ToolArguments,
        "handler": _clear_cart,
        "requires_user": True,
    },

    "review_checkout": {
        "description": (
            "Show a read-only checkout preview with cart items, quantities, "
            "subtotal and saved delivery address. This tool does not place "
            "an order and does not constitute user confirmation."
        ),
        "schema": ToolArguments,
        "handler": _review_checkout,
        "requires_user": True,
    },

    "checkout": {
        "description": (
            "Place an order using the authenticated user's active cart. "
            "Only execute after explicit customer confirmation of the "
            "checkout summary. The delivery address is optional when "
            "the user's saved address is available. Never ask the customer "
            "for internal identifiers or idempotency keys. "
            "The backend generates the idempotency key automatically."
        ),
        "schema": CheckoutArgs,
        "handler": _checkout,
        "requires_user": True,
    },

    # Order tools

    "get_order": {
        "description": (
            "Retrieve the authenticated user's order details and current "
            "simulated delivery status using the order ID."
        ),
        "schema": OrderDetailsArgs,
        "handler": _get_order,
        "requires_user": True,
    },

    "get_order_history": {
        "description": (
            "Retrieve the authenticated user's order history, with "
            "pagination using limit and offset."
        ),
        "schema": OrderHistoryArgs,
        "handler": _get_order_history,
        "requires_user": True,
    },

    "cancel_order": {
        "description": (
            "Request cancellation of one of the authenticated user's orders. "
            "The backend determines whether cancellation is still permitted."
        ),
        "schema": OrderDetailsArgs,
        "handler": _cancel_order,
        "requires_user": True,
    },

    # --- Hackathon MCP contract aliases ---
    "get_menu": {
        "description": (
            "Get a restaurant's available menu, filtered by the "
            "authenticated user's saved dietary and allergen restrictions."
        ),
        "schema": RestaurantMenuArgs,
        "handler": _get_restaurant_menu,
        "requires_user": True,
    },
    "view_cart": {
        "description": (
            "View the authenticated user's active cart, including restaurant, "
            "dish names, quantities, prices and subtotal."
        ),
        "schema": ToolArguments,
        "handler": _get_cart,
        "requires_user": True,
    },
    "preview_order": {
        "description": (
            "Validate the active cart and return an order preview with a "
            "persisted, expiring confirmation_id required by place_order."
        ),
        "schema": PreviewOrderArgs,
        "handler": _preview_order,
        "requires_user": True,
    },
    "place_order": {
        "description": (
            "Place an order using a valid, unexpired confirmation_id returned "
            "by preview_order. Orders above ₹2,000 require high_value_confirmed=True."
        ),
        "schema": PlaceOrderArgs,
        "handler": _place_order,
        "requires_user": True,
    },
    "track_order": {
        "description": (
            "Track the authenticated user's order details and current "
            "simulated delivery status using the order ID."
        ),
        "schema": OrderDetailsArgs,
        "handler": _get_order,
        "requires_user": True,
    },
}


# -------------------------------------------------------------------
# Tool catalogue
# -------------------------------------------------------------------


def get_tool_catalogue() -> list[dict[str, Any]]:
    """
    Return available tool names, descriptions and JSON argument schemas.

    The same catalogue can be supplied to the Interpretation Agent
    and exposed through the MCP adapter.
    """

    catalogue = []

    for name, definition in TOOL_REGISTRY.items():
        catalogue.append({
            "tool_name": name,
            "description": definition["description"],
            "arguments_schema": (
                definition["schema"].model_json_schema()
            ),
        })

    return catalogue


# -------------------------------------------------------------------
# Shared tool executor
# -------------------------------------------------------------------


async def execute_tool(
    tool_name: str,
    arguments: dict[str, Any],
    *,
    user_id: str,
) -> dict[str, Any]:
    """
    Validate and execute one allowlisted AI tool.

    user_id must come from the authenticated backend or MCP context.
    It must never come from AI-generated tool arguments.
    """

    definition = TOOL_REGISTRY.get(tool_name)

    if definition is None:
        return {
            "success": False,
            "error": {
                "code": "unknown_tool",
                "message": "The requested tool is not available.",
            },
        }

    if not isinstance(arguments, dict):
        return {
            "success": False,
            "error": {
                "code": "invalid_arguments",
                "message": "Tool arguments must be a JSON object.",
            },
        }

    if definition["requires_user"] and (
        not isinstance(user_id, str) or not user_id.strip()
    ):
        return {
            "success": False,
            "error": {
                "code": "authentication_required",
                "message": "Authentication is required for this tool.",
            },
        }

    try:
        validated_args = definition["schema"].model_validate(arguments)

        if definition["requires_user"]:
            result = await asyncio.to_thread(
                definition["handler"],
                validated_args,
                user_id,
            )
        else:
            result = await asyncio.to_thread(
                definition["handler"],
                validated_args,
            )

        return {
            "success": True,
            "tool_name": tool_name,
            "data": _to_json_compatible(result),
        }

    except ValidationError as exc:
        return {
            "success": False,
            "error": {
                "code": "invalid_arguments",
                "message": (
                    "The tool arguments did not match its contract."
                ),
                "details": exc.errors(include_url=False),
            },
        }

    except HTTPException as exc:
        return {
            "success": False,
            "error": {
                "code": "tool_execution_error",
                "message": str(exc.detail),
                "status_code": exc.status_code,
            },
        }

    except Exception:
        logger.exception(
            "Tool execution failed: %s",
            tool_name,
        )

        return {
            "success": False,
            "error": {
                "code": "tool_execution_error",
                "message": (
                    "The requested operation could not be completed."
                ),
            },
        }

