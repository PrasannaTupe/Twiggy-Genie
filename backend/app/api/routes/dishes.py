
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies.auth import get_current_user
from app.repositories.dish_repository import (
    get_dish_by_id,
    list_dishes,
)
from app.services.dish_service import search_personalized_dishes


router = APIRouter(prefix="/api/dishes", tags=["Dishes"])


@router.get("")
def search_dishes(
    restaurant_id: str | None = None,
    veg_type: str | None = Query(
        default=None,
        pattern="^(veg|egg|nonveg)$",
    ),
    jain_friendly: bool | None = None,
    max_price: float | None = Query(default=None, ge=0),
    max_spice_level: int | None = Query(default=None, ge=0, le=5),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    available_only: bool = True,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[dict[str, Any]]:
    """Search the public dish catalogue using optional filters."""
    return list_dishes(
        restaurant_id=restaurant_id,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        max_price=max_price,
        max_spice_level=max_spice_level,
        min_rating=min_rating,
        available_only=available_only,
        limit=limit,
        offset=offset,
    )


@router.get("/recommendations")
def personalized_dish_recommendations(
    restaurant_id: str | None = None,
    veg_type: str | None = Query(
        default=None,
        pattern="^(veg|egg|nonveg)$",
    ),
    jain_friendly: bool | None = None,
    max_price: float | None = Query(default=None, ge=0),
    max_spice_level: int | None = Query(default=None, ge=0, le=5),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    claims: dict[str, Any] = Depends(get_current_user),
) -> list[dict[str, Any]]:
    """Return available dishes matching the authenticated user's restrictions."""
    return search_personalized_dishes(
        user_id=claims["sub"],
        restaurant_id=restaurant_id,
        veg_type=veg_type,
        jain_friendly=jain_friendly,
        max_price=max_price,
        max_spice_level=max_spice_level,
        min_rating=min_rating,
        limit=limit,
        offset=offset,
    )


@router.get("/{dish_id}")
def dish_details(dish_id: str) -> dict[str, Any]:
    """Retrieve details for one dish."""
    dish = get_dish_by_id(dish_id)

    if dish is None:
        raise HTTPException(
            status_code=404,
            detail="Dish not found.",
        )

    return dish
