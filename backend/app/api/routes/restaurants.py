
from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.repositories.restaurant_repository import (
    get_restaurant_by_id,
    list_restaurants,
)
from app.repositories.dish_repository import get_restaurant_menu

from app.repositories.restaurant_repository import (
    get_restaurant_by_id,
    list_restaurants,
    get_restaurant_filter_options,
    count_restaurants,
)

router = APIRouter(prefix="/api/restaurants", tags=["Restaurants"])


@router.get("")
def search_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    price_band: int | None = Query(default=None, ge=1, le=4),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[dict[str, Any]]:
    """Search restaurants using optional filters."""
    return list_restaurants(
        city=city,
        cuisine=cuisine,
        is_open=is_open,
        min_rating=min_rating,
        price_band=price_band,
        limit=limit,
        offset=offset,
    )


@router.get("/filters")
def restaurant_filter_options() -> dict[str, Any]:
    """Return available restaurant filter options."""
    return get_restaurant_filter_options()


@router.get("/count")
def restaurant_count(
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    price_band: int | None = Query(default=None, ge=1, le=4),
) -> dict[str, int]:
    """Return the number of restaurants matching the filters."""
    total = count_restaurants(
        city=city,
        cuisine=cuisine,
        is_open=is_open,
        min_rating=min_rating,
        price_band=price_band,
    )

    return {"total": total}


@router.get("/{restaurant_id}")
def restaurant_details(restaurant_id: str) -> dict[str, Any]:
    """Retrieve details for one restaurant."""
    restaurant = get_restaurant_by_id(restaurant_id)

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found.",
        )

    return restaurant


@router.get("/{restaurant_id}/menu")
def restaurant_menu(
    restaurant_id: str,
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[dict[str, Any]]:
    """Retrieve available dishes for a restaurant."""
    restaurant = get_restaurant_by_id(restaurant_id)

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found.",
        )

    from app.repositories.dish_repository import list_dishes

    return list_dishes(
        restaurant_id=restaurant_id,
        available_only=True,
        limit=limit,
        offset=offset,
    )
