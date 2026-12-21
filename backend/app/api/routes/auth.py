
from typing import Any

from fastapi import APIRouter, Depends

from app.api.dependencies.auth import get_current_user


router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.get("/me")
def get_authenticated_user(
    claims: dict[str, Any] = Depends(get_current_user),
) -> dict[str, str]:
    """Return the identity from the verified Clerk session."""
    return {
        "clerk_user_id": claims["sub"],
    }
