from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    # Application
    app_name: str = "Twiggy Genie"
    app_env: str = "development"
    debug: bool = True

    backend_base_url: str = "http://127.0.0.1:8000"
    frontend_base_url: str = "http://localhost:3000"
    cors_origins: str = "http://localhost:3000"

    # Supabase
    supabase_url: str
    supabase_secret_key: str = Field(
        validation_alias=AliasChoices(
            "SUPABASE_SECRET_KEY",
            "SUPABASE_SERVICE_ROLE_KEY",
        )
    )

    # Clerk
    clerk_issuer: str = ""
    clerk_jwks_url: str = ""

    # OpenRouter
    openrouter_api_key1: str = ""
    openrouter_api_key2: str = ""
    openrouter_api_key3: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # Fallback model for other agents
    openrouter_model: str = "openrouter/free"

    # Dedicated agent models
    openrouter_interpretation_model: str = "google/gemma-4-31b-it:free"
    openrouter_answer_model: str = "z-ai/glm-5.3:free"

    ai_request_timeout: int = 45
    ai_max_tool_rounds: int = 5

    # MCP and evaluation
    mcp_token_pepper: str
    eval_token_ttl_seconds: int = 86400

    # Order simulator
    order_simulator_enabled: bool = True
    order_simulator_interval_seconds: int = 30

    # Prompt configuration
    prompt_cache_ttl_seconds: int = 60

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()