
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


def get_model_ladder(prompt_key: str) -> list[str]:
    """
    Return the preferred model followed by its fallback.

    Only uses the two configured model IDs.
    """

    if prompt_key == "interpretation_agent":
        candidates = [
            "nvidia/nemotron-3.5-lightning:free",
            settings.openrouter_interpretation_model,
            "google/gemma-4-26b-a4b-it:free",
            "liquid/lfm-3-1.7b:free",
            "z-ai/glm-5.3:free",
            "~z-ai/glm-latest:free",
            "openrouter/free",
            settings.openrouter_answer_model,
        ]

    elif prompt_key == "answer_agent":
        candidates = [
            "nvidia/nemotron-3.5-lightning:free",
            settings.openrouter_answer_model,
            "z-ai/glm-5.3:free",
            "~z-ai/glm-latest:free",
            "nvidia/nemotron-3-ultra-550b-a55b:free",
            "nvidia/nemotron-3.5-super-vl:free",
            "particle-ai/particle-1:free",
            "liquid/lfm-3-1.7b:free",
            "openrouter/free",
            settings.openrouter_interpretation_model,
        ]

    else:
        candidates = [settings.openrouter_model]

    # Remove empty values and duplicate model IDs.
    return list(dict.fromkeys(
        model.strip()
        for model in candidates
        if isinstance(model, str) and model.strip()
    ))


async def get_system_prompt(prompt_key: str) -> tuple[str, int]:
    """Fetch the latest active prompt from Supabase, using a TTL cache."""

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


def _should_fallback(status_code: int) -> bool:
    """Determine whether another model should be attempted."""

    return (
        status_code == 404
        or status_code == 429
        or 500 <= status_code <= 599
    )


async def _request_model(
    client: httpx.AsyncClient,
    *,
    model: str,
    prompt_key: str,
    messages: list[dict[str, Any]],
    temperature: float,
    max_tokens: int | None,
    response_format: dict[str, Any] | None,
) -> dict[str, Any]:

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }

    if max_tokens is not None:
        payload["max_tokens"] = max_tokens

    if response_format is not None:
        payload["response_format"] = response_format

        if (
            prompt_key == "answer_agent"
            and response_format.get("type") == "json_schema"
        ):
            payload["provider"] = {
                "require_parameters": True,
            }

    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "X-Title": settings.app_name,
    }

    response = await client.post(
        f"{settings.openrouter_base_url.rstrip('/')}/chat/completions",
        headers=headers,
        json=payload,
    )

    response.raise_for_status()

    return response.json()


async def call_ai(
    prompt_key: str,
    messages: list[dict[str, Any]],
    *,
    temperature: float = 0.2,
    max_tokens: int | None = None,
    response_format: dict[str, Any] | None = None,
) -> AICompletion:
    """
    Call OpenRouter using a named Supabase system prompt.

    Tries the preferred model first and then the configured fallback.
    """

    if not messages:
        raise ValueError("At least one conversation message is required.")

    if not 0 <= temperature <= 2:
        raise ValueError("Temperature must be between 0 and 2.")

    if max_tokens is not None and max_tokens <= 0:
        raise ValueError("max_tokens must be greater than zero.")

    system_prompt, prompt_version = await get_system_prompt(prompt_key)

    request_messages = [
        {
            "role": "system",
            "content": system_prompt,
        },
        *messages,
    ]

    model_ladder = get_model_ladder(prompt_key)

    if not model_ladder:
        raise AIGatewayError("No AI models are configured.")

    last_error: Exception | None = None

    async with httpx.AsyncClient(
        timeout=settings.ai_request_timeout
    ) as client:

        for index, model in enumerate(model_ladder):
            logger.info(
                "[AI] Attempting model %s/%s | Agent: %s | Model: %s",
                index + 1,
                len(model_ladder),
                prompt_key,
                model,
            )

            try:
                data = await _request_model(
                    client,
                    model=model,
                    prompt_key=prompt_key,
                    messages=request_messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format=response_format,
                )

                choices = data.get("choices", [])

                if not choices:
                    raise OpenRouterError(
                        "OpenRouter returned no completion choices."
                    )

                content = choices[0]["message"]["content"]

                if not isinstance(content, str) or not content.strip():
                    raise OpenRouterError(
                        "OpenRouter returned an empty response."
                    )

                actual_model = data.get("model", model)

                logger.info(
                    "[AI] Successful response | Agent: %s | Model: %s",
                    prompt_key,
                    actual_model,
                )

                if index > 0:
                    logger.warning(
                        "[AI] Fallback succeeded | Agent: %s | Model: %s",
                        prompt_key,
                        actual_model,
                    )

                return AICompletion(
                    content=content,
                    model=actual_model,
                    prompt_key=prompt_key,
                    prompt_version=prompt_version,
                    usage=data.get("usage"),
                )

            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code

                logger.error(
                    "[AI] Model failed | Agent: %s | Model: %s | "
                    "HTTP: %s | Response: %s",
                    prompt_key,
                    model,
                    status_code,
                    exc.response.text[:1000],
                )

                if not _should_fallback(status_code):
                    raise OpenRouterError(
                        f"OpenRouter request failed with status {status_code}."
                    ) from exc

                last_error = exc

            except (httpx.TimeoutException, httpx.RequestError) as exc:
                logger.warning(
                    "[AI] Model connection failed | Agent: %s | Model: %s | "
                    "Error: %s",
                    prompt_key,
                    model,
                    str(exc),
                )

                last_error = exc

            except OpenRouterError as exc:
                logger.warning(
                    "[AI] Invalid model response | Agent: %s | Model: %s",
                    prompt_key,
                    model,
                )
                last_error = exc

            if index < len(model_ladder) - 1:
                logger.warning(
                    "[AI] Falling back | Agent: %s | Next model: %s",
                    prompt_key,
                    model_ladder[index + 1],
                )

    logger.error(
        "[AI] All configured models failed | Agent: %s",
        prompt_key,
    )

    raise OpenRouterError(
        "All configured AI models failed. Please try again shortly."
    ) from last_error


async def invalidate_prompt_cache(
    prompt_key: str | None = None,
) -> None:
    """Invalidate one cached prompt or all cached prompts."""

    async with _prompt_cache_lock:
        if prompt_key is None:
            _prompt_cache.clear()
        else:
            _prompt_cache.pop(prompt_key.strip(), None)
