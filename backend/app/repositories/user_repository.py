
from typing import Any

from supabase import Client

from app.db.supabase import get_supabase_client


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
