
from typing import Any

from supabase import Client

from app.db.supabase import get_supabase_client
from datetime import datetime, timezone

from fastapi import HTTPException

def sync_clerk_user(
    clerk_user_id: str,
    claims: dict[str, Any],
    client: Client | None = None,
) -> dict[str, Any]:
    """Create or update a user and ensure their profile exists."""
    db = client or get_supabase_client()

    user_data: dict[str, Any] = {
        "id": clerk_user_id,
    }

    # Only sync identity fields actually present in verified JWT claims.
    for field in ("email", "name", "phone_number"):
        value = claims.get(field)
        if isinstance(value, str) and value.strip():
            db_field = "full_name" if field == "name" else (
                "phone" if field == "phone_number" else "email"
            )
            user_data[db_field] = value.strip()

    db.table("users").upsert(
        user_data,
        on_conflict="id",
    ).execute()

    # Create a default profile only if one does not already exist.
    db.table("user_profiles").upsert(
        {"user_id": clerk_user_id},
        on_conflict="user_id",
        ignore_duplicates=True,
    ).execute()

    user_response = (
        db.table("users")
        .select("*")
        .eq("id", clerk_user_id)
        .single()
        .execute()
    )

    profile_response = (
        db.table("user_profiles")
        .select("*")
        .eq("user_id", clerk_user_id)
        .single()
        .execute()
    )

    return {
        "user": user_response.data,
        "profile": profile_response.data,
    }


def get_user_profile(
    clerk_user_id: str,
    client: Client | None = None,
) -> dict[str, Any]:
    """Retrieve or create the authenticated user's profile."""
    db = client or get_supabase_client()

    if not clerk_user_id or not clerk_user_id.strip():
        raise HTTPException(
            status_code=401,
            detail="Authenticated user ID is required.",
        )

    # Ensure this user has a profile.
    # ignore_duplicates preserves any existing preferences.
    db.table("user_profiles").upsert(
        {"user_id": clerk_user_id},
        on_conflict="user_id",
        ignore_duplicates=True,
    ).execute()

    # Use a normal list response instead of .single().
    response = (
        db.table("user_profiles")
        .select("*")
        .eq("user_id", clerk_user_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise HTTPException(
            status_code=500,
            detail="Could not create or retrieve user profile.",
        )

    return response.data[0]


def update_user_profile(
    clerk_user_id: str,
    updates: dict[str, Any],
    client: Client | None = None,
) -> dict[str, Any]:
    """Update only the supplied fields of the authenticated user's profile."""
    db = client or get_supabase_client()

    existing = get_user_profile(clerk_user_id, db)

    updated_data = {
        **existing,
        **updates,
    }

    # Validate the combined budget, including previously saved values.
    budget_min = updated_data.get("budget_min")
    budget_max = updated_data.get("budget_max")

    if (
        budget_min is not None
        and budget_max is not None
        and budget_min > budget_max
    ):
        raise HTTPException(
            status_code=422,
            detail="Minimum budget cannot exceed maximum budget.",
        )

    updates["updated_at"] = datetime.now(timezone.utc).isoformat()

    response = (
        db.table("user_profiles")
        .update(updates)
        .eq("user_id", clerk_user_id)
        .execute()
    )

    if not response.data:
        raise HTTPException(
            status_code=404,
            detail="User profile could not be updated.",
        )

    return response.data[0]
