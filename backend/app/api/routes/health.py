
from fastapi import APIRouter

from app.config import settings


router = APIRouter(tags=["Health"])


@router.get("/api/health")
async def health_check():
    """
    Basic application health check.
    Database connectivity will be checked separately.
    """
    return {
        "status": "ok",
        "service": "twiggy-genie-backend",
        "environment": settings.app_env,
    }
