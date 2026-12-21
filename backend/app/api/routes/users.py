
from typing import Any

from fastapi import APIRouter, Depends

from app.api.dependencies.auth import get_current_user
from app.repositories.user_repository import sync_clerk_user

router = APIRouter(prefix="/api/users", tags=["Users"])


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
