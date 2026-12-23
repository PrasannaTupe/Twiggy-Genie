
import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import settings
from app.db.supabase import get_supabase_client


logger = logging.getLogger(__name__)


class AIGatewayError(Exception):
    """Base exception for AI gateway failures."""


class PromptNotFoundError(AIGatewayError):
    """Raised when an active prompt cannot be found."""


class OpenRouterError(AIGatewayError):
    """Raised when OpenRouter returns an error or invalid response."""


@dataclass
class PromptCacheEntry:
    content: str
    version: int
    expires_at: float


@dataclass
class AICompletion:
    content: str
    model: str
    prompt_key: str
    prompt_version: int
    usage: dict[str, Any] | None = None


_prompt_cache: dict[str, PromptCacheEntry] = {}
_prompt_cache_lock = asyncio.Lock()


async def get_system_prompt(prompt_key: str) -> tuple[str, int]:
    """
    Fetch the latest active prompt from Supabase.

    Prompts are cached for the configured TTL.
    """
    prompt_key = prompt_key.strip()

    if not prompt_key:
        raise ValueError("Prompt key cannot be empty.")

    now = time.monotonic()

    async with _prompt_cache_lock:
        cached = _prompt_cache.get(prompt_key)

        if cached and cached.expires_at > now:
            return cached.content, cached.version

    try:
        response = await asyncio.to_thread(
            lambda: (
                get_supabase_client()
                .table("system_prompts")
                .select("content, version")
                .eq("prompt_key", prompt_key)
                .eq("is_active", True)
                .order("version", desc=True)
                .limit(1)
                .execute()
            )
        )
    except Exception as exc:
        logger.exception("Failed to retrieve prompt '%s'.", prompt_key)
        raise AIGatewayError(
            f"Could not retrieve system prompt '{prompt_key}'."
        ) from exc

    rows = response.data or []

    if not rows:
        raise PromptNotFoundError(
            f"No active system prompt found for '{prompt_key}'."
        )

    content = rows[0].get("content")
    version = rows[0].get("version")

    if not isinstance(content, str) or not content.strip():
        raise AIGatewayError(
            f"System prompt '{prompt_key}' has empty content."
        )

    if not isinstance(version, int):
        raise AIGatewayError(
            f"System prompt '{prompt_key}' has an invalid version."
        )

    ttl = max(0, settings.prompt_cache_ttl_seconds)

    if ttl > 0:
        async with _prompt_cache_lock:
            _prompt_cache[prompt_key] = PromptCacheEntry(
                content=content,
                version=version,
                expires_at=time.monotonic() + ttl,
            )

    return content, version


async def call_ai(
    prompt_key: str,
    messages: list[dict[str, Any]],
    *,
    temperature: float = 0.2,
    max_tokens: int | None = None,
    response_format: dict[str, Any] | None = None,
) -> AICompletion:
    """
    Call OpenRouter using a named system prompt.

    All AI agents should use this function instead of calling
    OpenRouter directly.

    Args:
        prompt_key: Active prompt name stored in Supabase.
        messages: Conversation messages, excluding the system prompt.
        temperature: Model response temperature.
        max_tokens: Optional maximum response token count.
        response_format: Optional OpenAI-compatible response format,
            e.g. {"type": "json_object"}.
    """
    if not messages:
        raise ValueError("At least one conversation message is required.")

    if not 0 <= temperature <= 2:
        raise ValueError("Temperature must be between 0 and 2.")

    system_prompt, prompt_version = await get_system_prompt(prompt_key)

    request_messages = [
        {
            "role": "system",
            "content": system_prompt,
        },
        *messages,
    ]

    payload: dict[str, Any] = {
        "model": settings.openrouter_model,
        "messages": request_messages,
        "temperature": temperature,
    }

    if max_tokens is not None:
        if max_tokens <= 0:
            raise ValueError("max_tokens must be greater than zero.")
        payload["max_tokens"] = max_tokens

    if response_format is not None:
        payload["response_format"] = response_format

    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "X-Title": settings.app_name,
    }

    try:
        async with httpx.AsyncClient(
            timeout=settings.ai_request_timeout
        ) as client:
            response = await client.post(
                f"{settings.openrouter_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
            )

        response.raise_for_status()
        data = response.json()

    except httpx.TimeoutException as exc:
        logger.warning("OpenRouter request timed out.")
        raise OpenRouterError(
            "The AI request timed out. Please try again."
        ) from exc

    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code

        logger.error(
            "OpenRouter returned HTTP %s: %s",
            status_code,
            exc.response.text[:1000],
        )

        raise OpenRouterError(
            f"OpenRouter request failed with status {status_code}."
        ) from exc

    except httpx.RequestError as exc:
        logger.exception("Could not connect to OpenRouter.")
        raise OpenRouterError(
            "Could not connect to the AI service."
        ) from exc

    except ValueError as exc:
        logger.exception("OpenRouter returned invalid JSON.")
        raise OpenRouterError(
            "The AI service returned an invalid response."
        ) from exc

    try:
        choices = data.get("choices", [])

        if not choices:
            raise ValueError("No completion choices returned.")

        content = choices[0]["message"]["content"]

        if not isinstance(content, str) or not content.strip():
            raise ValueError("The AI response was empty.")

        return AICompletion(
            content=content,
            model=data.get("model", settings.openrouter_model),
            prompt_key=prompt_key,
            prompt_version=prompt_version,
            usage=data.get("usage"),
        )

    except (KeyError, IndexError, TypeError, ValueError) as exc:
        logger.exception("Unexpected OpenRouter response structure.")
        raise OpenRouterError(
            "The AI service returned an unexpected response."
        ) from exc


async def invalidate_prompt_cache(prompt_key: str | None = None) -> None:
    """
    Invalidate one cached prompt or all cached prompts.

    Useful after updating prompts in Supabase.
    """
    async with _prompt_cache_lock:
        if prompt_key is None:
            _prompt_cache.clear()
        else:
            _prompt_cache.pop(prompt_key.strip(), None)
