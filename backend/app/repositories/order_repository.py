
from typing import Any
from uuid import UUID

from supabase import Client

from app.db.supabase import get_supabase_client


def _db(client: Client | None = None) -> Client:
    return client or get_supabase_client()


def place_order_rpc(
    user_id: str,
    idempotency_key: str,
    delivery_address: str,
    delivery_lat: float | None,
    delivery_lng: float | None,
    delivery_fee: float,
    prep_seconds: int,
    delivery_seconds: int,
    client: Client | None = None,
) -> dict[str, Any]:
    response = _db(client).rpc(
        "place_order",
        {
            "p_user_id": user_id,
            "p_idempotency_key": idempotency_key,
            "p_delivery_address": delivery_address,
            "p_delivery_lat": delivery_lat,
            "p_delivery_lng": delivery_lng,
            "p_delivery_fee": delivery_fee,
            "p_prep_seconds": prep_seconds,
            "p_delivery_seconds": delivery_seconds,
        },
    ).execute()

    if not isinstance(response.data, dict):
        raise RuntimeError("Order placement returned an invalid response.")

    return response.data


def get_order_by_idempotency_key(
    user_id: str,
    idempotency_key: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    """Find an existing order for an idempotent checkout request."""
    db = _db(client)

    response = (
        db.table("orders")
        .select("id,status")
        .eq("user_id", user_id)
        .eq("idempotency_key", idempotency_key)
        .maybe_single()
        .execute()
    )

    if response is None:
        return None

    return response.data


def advance_order(
    order_id: UUID,
    user_id: str,
    client: Client | None = None,
) -> dict[str, Any]:
    response = _db(client).rpc(
        "advance_simulated_order",
        {
            "p_order_id": str(order_id),
            "p_user_id": user_id,
        },
    ).execute()

    return response.data


def advance_due_orders(client: Client | None = None) -> int:
    response = _db(client).rpc("advance_due_orders", {}).execute()
    return int(response.data or 0)


def cancel_order_rpc(
    order_id: UUID,
    user_id: str,
    client: Client | None = None,
) -> dict[str, Any]:
    response = _db(client).rpc(
        "cancel_order",
        {
            "p_order_id": str(order_id),
            "p_user_id": user_id,
        },
    ).execute()

    return response.data


def get_order(
    order_id: UUID,
    user_id: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    db = _db(client)

    response = (
        db.table("orders")
        .select("*")
        .eq("id", str(order_id))
        .eq("user_id", user_id)
        .maybe_single()
        .execute()
    )

    if not response.data:
        return None

    order = response.data

    items_response = (
        db.table("order_items")
        .select("*")
        .eq("order_id", str(order_id))
        .order("created_at")
        .execute()
    )

    history_response = (
        db.table("order_status_history")
        .select("*")
        .eq("order_id", str(order_id))
        .order("created_at")
        .execute()
    )

    order["items"] = items_response.data or []
    order["status_history"] = history_response.data or []

    return order


def list_user_orders(
    user_id: str,
    limit: int = 20,
    offset: int = 0,
    client: Client | None = None,
) -> list[dict[str, Any]]:
    response = (
        _db(client)
        .table("orders")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )

    return response.data or []
