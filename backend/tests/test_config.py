
from app.config import settings


def test_required_configuration_is_loaded():
    assert settings.supabase_url.startswith("https://")
    assert settings.supabase_secret_key
    assert settings.openrouter_api_key
    assert settings.mcp_token_pepper


def test_cors_origins_are_parsed():
    assert "http://localhost:3000" in settings.cors_origin_list
