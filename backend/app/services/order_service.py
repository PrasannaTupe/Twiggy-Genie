
from typing import Any
from uuid import UUID

from fastapi import HTTPException

from app.repositories import order_repository


def get_user_order(
    user_id: str,
    order_id: UUID,
) -> dict[str, Any]:
    """Advance the simulated order and return its latest state."""
    try:
        order_repository.advance_order(order_id, user_id)
    except Exception as exc:
        if "order not found" in str(exc).lower():
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            ) from exc
        raise

    order = order_repository.get_order(order_id, user_id)

    if not order:
        raise HTTPException(status_code=404, detail="Order not found.")

    return order


def get_user_order_history(
    user_id: str,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    return order_repository.list_user_orders(
        user_id=user_id,
        limit=limit,
        offset=offset,
    )


def cancel_user_order(
    user_id: str,
    order_id: UUID,
) -> dict[str, Any]:
    try:
        result = order_repository.cancel_order_rpc(
            order_id=order_id,
            user_id=user_id,
        )
    except Exception as exc:
        message = str(exc).lower()

        if "order not found" in message:
            raise HTTPException(
                status_code=404,
                detail="Order not found.",
            ) from exc

        if "can no longer be cancelled" in message:
            raise HTTPException(
                status_code=409,
                detail="This order can no longer be cancelled.",
            ) from exc

        raise

    if not result.get("cancelled", False):
        raise HTTPException(
            status_code=409,
            detail="Preparation has started. This order can no longer be cancelled.",
        )

    return result
