
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api.dependencies.auth import get_current_user
from app.schemas.order import CheckoutRequest, OrderResponse
from app.services.checkout_service import checkout_user_cart
from app.services.order_service import (
    cancel_user_order,
    get_user_order,
    get_user_order_history,
)

router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.post("/checkout", status_code=201)
def checkout(
    payload: CheckoutRequest,
    claims: dict[str, Any] = Depends(get_current_user),
):
    """Place an order from the authenticated user's active cart."""
    return checkout_user_cart(
        user_id=claims["sub"],
        delivery_address=payload.delivery_address,
        delivery_lat=payload.delivery_lat,
        delivery_lng=payload.delivery_lng,
        idempotency_key=payload.idempotency_key,
    )


@router.get("")
def order_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    claims: dict[str, Any] = Depends(get_current_user),
):
    return get_user_order_history(
        user_id=claims["sub"],
        limit=limit,
        offset=offset,
    )


@router.get("/{order_id}", response_model=OrderResponse)
def order_details(
    order_id: UUID,
    claims: dict[str, Any] = Depends(get_current_user),
):
    return get_user_order(
        user_id=claims["sub"],
        order_id=order_id,
    )


@router.post("/{order_id}/cancel")
def cancel_order(
    order_id: UUID,
    claims: dict[str, Any] = Depends(get_current_user),
):
    return cancel_user_order(
        user_id=claims["sub"],
        order_id=order_id,
    )
