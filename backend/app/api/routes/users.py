
from typing import Any

from fastapi import APIRouter, Depends

from app.api.dependencies.auth import get_current_user

router = APIRouter(prefix="/api/users", tags=["Users"])
from app.repositories.user_repository import (
    get_user_profile,
    sync_clerk_user,
    update_user_profile,
)
from app.schemas.user_profile import UserProfileUpdate

@router.get("/me")
def get_my_user(
    claims: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Sync the authenticated Clerk user and return their records."""
    clerk_user_id = claims["sub"]

    return sync_clerk_user(
        clerk_user_id=clerk_user_id,
        claims=claims,
    )


@router.get("/me/profile")
def get_my_profile(
    claims: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Ensure the authenticated user exists before returning their profile."""
    clerk_user_id = claims["sub"]

    sync_clerk_user(
        clerk_user_id=clerk_user_id,
        claims=claims,
    )

    return get_user_profile(clerk_user_id)


@router.patch("/me/profile")
def update_my_profile(
    profile: UserProfileUpdate,
    claims: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Update the authenticated user's profile."""
    updates = profile.model_dump(exclude_unset=True)

    if not updates:
        return get_user_profile(claims["sub"])

    return update_user_profile(
        clerk_user_id=claims["sub"],
        updates=updates,
    )

