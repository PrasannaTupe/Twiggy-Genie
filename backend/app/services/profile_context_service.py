
from typing import Any

from app.repositories.user_repository import get_user_profile


def get_ai_profile_context(user_id: str) -> dict[str, Any]:
    """
    Return only the saved preferences needed by the AI agents.

    user_id must come from the authenticated backend context.
    Never accept it from AI-generated arguments.
    """
    if not isinstance(user_id, str) or not user_id.strip():
        raise ValueError("An authenticated user ID is required.")

    profile = get_user_profile(user_id) or {}

    return {
        "dietary_preferences": profile.get("dietary_preferences") or {},
        "allergens": profile.get("allergens") or [],
        "city": profile.get("city"),
        "budget_min": profile.get("budget_min"),
        "budget_max": profile.get("budget_max"),
        "additional_preferences": (
            profile.get("additional_preferences") or {}
        ),
    }
