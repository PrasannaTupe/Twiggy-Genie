
from functools import lru_cache

from supabase import Client, create_client

from app.config import settings


@lru_cache(maxsize=1)
def get_supabase_client() -> Client:
    """
    Create one reusable Supabase client.

    The service key is only used inside the backend.
    """
    if not settings.supabase_url:
        raise ValueError("SUPABASE_URL is not configured.")

    if not settings.supabase_secret_key:
        raise ValueError("Supabase secret key is not configured.")

    return create_client(
        settings.supabase_url,
        settings.supabase_secret_key,
    )
