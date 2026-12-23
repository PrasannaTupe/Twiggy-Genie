
import asyncio
import logging
from typing import Any, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.repositories.restaurant_repository import (
    get_restaurant_by_id,
    list_restaurants,
)
from app.services.dish_service import search_personalized_dishes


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


# -------------------------------------------------------------------
# Tool implementations
# -------------------------------------------------------------------

def _search_restaurants(args: SearchRestaurantsArgs) -> list[dict[str, Any]]:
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
    # Uses the personalized dish service so menu results respect
    # the authenticated user's dietary and allergen restrictions.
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
# Allowlisted registry
# -------------------------------------------------------------------

TOOL_REGISTRY = {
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
        "description": "Get the details of one restaurant using its restaurant ID.",
        "schema": RestaurantDetailsArgs,
        "handler": _get_restaurant_details,
        "requires_user": False,
    },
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
}


def get_tool_catalogue() -> list[dict[str, Any]]:
    """
    Return the available tool names, descriptions and JSON argument schemas.

    This catalogue can be supplied to the Interpretation Agent.
    """
    catalogue = []

    for name, definition in TOOL_REGISTRY.items():
        catalogue.append({
            "tool_name": name,
            "description": definition["description"],
            "arguments_schema": definition["schema"].model_json_schema(),
        })

    return catalogue


async def execute_tool(
    tool_name: str,
    arguments: dict[str, Any],
    *,
    user_id: str,
) -> dict[str, Any]:
    """
    Validate and execute one allowlisted tool.

    The user ID comes from the authenticated backend request,
    never from AI-generated arguments.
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

    if definition["requires_user"] and not user_id:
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
            "data": result,
        }

    except ValidationError as exc:
        return {
            "success": False,
            "error": {
                "code": "invalid_arguments",
                "message": "The tool arguments did not match its contract.",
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
        logger.exception("Tool execution failed: %s", tool_name)

        return {
            "success": False,
            "error": {
                "code": "tool_execution_error",
                "message": "The requested operation could not be completed.",
            },
        }
