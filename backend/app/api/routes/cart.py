
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies.auth import get_current_user
from app.schemas.cart import CartItemAdd, CartItemUpdate, CartResponse
from app.services import cart_service

router = APIRouter(prefix="/api/cart", tags=["Cart"])


@router.get("", response_model=CartResponse | None)
def get_my_cart(
    claims: dict[str, Any] = Depends(get_current_user),
):
    """Retrieve the authenticated user's active cart."""
    return cart_service.get_user_cart(claims["sub"])


@router.post("/items", response_model=CartResponse, status_code=200)
def add_cart_item(
    payload: CartItemAdd,
    claims: dict[str, Any] = Depends(get_current_user),
):
    return cart_service.add_item_to_cart(
        user_id=claims["sub"],
        dish_id=payload.dish_id,
        quantity=payload.quantity,
    )


@router.patch("/items/{item_id}", response_model=CartResponse)
def update_cart_item(
    item_id: str,
    payload: CartItemUpdate,
    claims: dict[str, Any] = Depends(get_current_user),
):
    return cart_service.update_user_cart_item(
        user_id=claims["sub"],
        item_id=item_id,
        quantity=payload.quantity,
    )


@router.delete("/items/{item_id}", response_model=CartResponse)
def remove_cart_item(
    item_id: str,
    claims: dict[str, Any] = Depends(get_current_user),
):
    return cart_service.remove_item_from_cart(
        user_id=claims["sub"],
        item_id=item_id,
    )


@router.delete("", response_model=CartResponse)
def clear_cart(
    claims: dict[str, Any] = Depends(get_current_user),
):
    return cart_service.clear_user_cart(claims["sub"])
