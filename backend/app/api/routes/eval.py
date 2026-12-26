import time
import uuid
from typing import Literal

import jwt
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.api.dependencies.auth import EVAL_TOKEN_ISSUER
from app.config import settings
from app.db.supabase import get_supabase_client

router = APIRouter(prefix="/api/eval", tags=["eval"])


class EvalProfileInput(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = "Bengaluru"
    budget: float | None = Field(default=500, ge=0)
    delivery_address: str | None = None


class EvalTokenRequest(BaseModel):
    profile: EvalProfileInput


class EvalTokenResponse(BaseModel):
    token: str


@router.post("/token", response_model=EvalTokenResponse)
def create_eval_token(payload: EvalTokenRequest) -> EvalTokenResponse:
    if not settings.mcp_token_pepper:
        raise HTTPException(
            status_code=503,
            detail="MCP_TOKEN_PEPPER is not configured.",
        )

    user_id = f"eval_{uuid.uuid4().hex}"
    profile = payload.profile
    supabase = get_supabase_client()

    # 1. Create isolated user row
    supabase.table("users").insert(
        {
            "id": user_id,
            "email": f"{user_id}@eval.twiggy.local",
            "full_name": "Eval User",
            "is_active": True,
        }
    ).execute()

    # 2. Map hackathon profile fields to user_profiles schema
    supabase.table("user_profiles").insert(
        {
            "user_id": user_id,
            "dietary_preferences": [profile.diet],
            "allergens": [a.strip().lower() for a in profile.allergens if a.strip()],
            "city": profile.city,
            "budget_max": profile.budget,
            "delivery_address": profile.delivery_address or f"Test Address, {profile.city}",
            "additional_preferences": {"is_eval_user": True},
        }
    ).execute()

    # 3. Sign HS256 bearer token usable on /api/* and /mcp
    now = int(time.time())
    claims = {
        "sub": user_id,
        "iss": EVAL_TOKEN_ISSUER,
        "iat": now,
        "exp": now + settings.eval_token_ttl_seconds,
        "scope": "eval mcp",
    }
    token = jwt.encode(claims, settings.mcp_token_pepper, algorithm="HS256")
    return EvalTokenResponse(token=token)