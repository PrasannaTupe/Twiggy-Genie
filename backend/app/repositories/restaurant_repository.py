
from typing import Any

from supabase import Client

from app.db.supabase import get_supabase_client


def get_restaurant_by_id(
    restaurant_id: str,
    client: Client | None = None,
) -> dict[str, Any] | None:
    """Retrieve one restaurant using its dataset ID."""
    db = client or get_supabase_client()

    response = (
        db.table("restaurants")
        .select("*")
        .eq("id", restaurant_id)
        .limit(1)
        .execute()
    )

    return response.data[0] if response.data else None


def list_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = None,
    price_band: int | None = None,
    limit: int = 20,
    offset: int = 0,
    client: Client | None = None,
) -> list[dict[str, Any]]:
    """Retrieve restaurants with optional filters."""
    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100.")

    if offset < 0:
        raise ValueError("Offset cannot be negative.")

    db = client or get_supabase_client()

    query = db.table("restaurants").select("*")

    if city:
        query = query.ilike("city", city.strip())

    if cuisine:
        query = query.ilike("cuisine", cuisine.strip())

    if is_open is not None:
        query = query.eq("is_open", is_open)

    if min_rating is not None:
        if not 0 <= min_rating <= 5:
            raise ValueError("Minimum rating must be between 0 and 5.")
        query = query.gte("rating", min_rating)

    if price_band is not None:
        if not 1 <= price_band <= 4:
            raise ValueError("Price band must be between 1 and 4.")
        query = query.eq("price_band", price_band)

    response = (
        query
        .order("rating", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )

    return response.data or []


def list_restaurant_coordinates(
    client: Client | None = None,
) -> list[dict[str, Any]]:
    """Retrieve coordinates for all restaurants."""
    db = client or get_supabase_client()

    response = (
        db.table("restaurants")
        .select("id,lat,lng")
        .execute()
    )

    return response.data or []


def get_restaurant_filter_options(
    client: Client | None = None,
) -> dict[str, Any]:
    """Retrieve available values for restaurant filters."""
    db = client or get_supabase_client()

    response = (
        db.table("restaurants")
        .select("city,cuisine,price_band")
        .execute()
    )

    rows = response.data or []

    return {
        "cities": sorted({
            row["city"].strip()
            for row in rows
            if row.get("city") and row["city"].strip()
        }),
        "cuisines": sorted({
            row["cuisine"].strip()
            for row in rows
            if row.get("cuisine") and row["cuisine"].strip()
        }),
        "price_bands": sorted({
            int(row["price_band"])
            for row in rows
            if row.get("price_band") is not None
        }),
        "total_restaurants": len(rows),
    }


def count_restaurants(
    city: str | None = None,
    cuisine: str | None = None,
    is_open: bool | None = None,
    min_rating: float | None = None,
    price_band: int | None = None,
    client: Client | None = None,
) -> int:
    """Count restaurants matching the supplied filters."""
    db = client or get_supabase_client()

    query = db.table("restaurants").select("id", count="exact")

    if city:
        query = query.ilike("city", city.strip())

    if cuisine:
        query = query.ilike("cuisine", cuisine.strip())

    if is_open is not None:
        query = query.eq("is_open", is_open)

    if min_rating is not None:
        query = query.gte("rating", min_rating)

    if price_band is not None:
        query = query.eq("price_band", price_band)

    response = query.execute()

    return response.count or 0

