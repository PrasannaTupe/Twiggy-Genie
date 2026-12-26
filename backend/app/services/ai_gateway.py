
import asyncio
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import settings
from app.db.supabase import get_supabase_client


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
    Return the existing preferred model followed by its fallbacks.
    Model order is unchanged.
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
        print(
            f"[AI] Failed to retrieve system prompt "
            f"| Agent: {prompt_key} | Error: {exc}"
        )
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


async def _request_model(
    client: httpx.AsyncClient,
    *,
    model: str,
    api_key: str,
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
        "Authorization": f"Bearer {api_key}",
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

    For each model:
      1. Try API key 1.
      2. If unsuccessful, retry the same model with API key 2.
      3. Only if both fail, move to the next model.

    Return immediately on the first successful response.
    """

    if not messages:
        raise ValueError("At least one conversation message is required.")

    if not 0 <= temperature <= 2:
        raise ValueError("Temperature must be between 0 and 2.")

    if max_tokens is not None and max_tokens <= 0:
        raise ValueError("max_tokens must be greater than zero.")

    api_keys = [
        settings.openrouter_api_key1,
        settings.openrouter_api_key2,
        settings.openrouter_api_key3,
    ]

    api_keys = [
        key.strip()
        for key in api_keys
        if isinstance(key, str) and key.strip()
    ]

    if not api_keys:
        raise AIGatewayError("No OpenRouter API keys are configured.")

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

        for model_index, model in enumerate(model_ladder):

            print(
                f"\n[AI] Model {model_index + 1}/{len(model_ladder)}"
                f" | Agent: {prompt_key}"
                f" | Model: {model}"
            )

            model_succeeded = False

            for key_index, api_key in enumerate(api_keys):

                print(
                    f"[AI] Trying API key {key_index + 1}/{len(api_keys)}"
                    f" | Agent: {prompt_key}"
                    f" | Model: {model}"
                )

                try:
                    data = await _request_model(
                        client,
                        model=model,
                        api_key=api_key,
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

                    print(
                        f"[AI] Successful response"
                        f" | Agent: {prompt_key}"
                        f" | Model: {actual_model}"
                        f" | API key: {key_index + 1}"
                    )

                    if model_index > 0:
                        print(
                            f"[AI] Model fallback succeeded"
                            f" | Agent: {prompt_key}"
                            f" | Model: {actual_model}"
                        )

                    if key_index > 0:
                        print(
                            f"[AI] API key fallback succeeded"
                            f" | Agent: {prompt_key}"
                            f" | Model: {actual_model}"
                        )

                    model_succeeded = True

                    return AICompletion(
                        content=content,
                        model=actual_model,
                        prompt_key=prompt_key,
                        prompt_version=prompt_version,
                        usage=data.get("usage"),
                    )

                except httpx.HTTPStatusError as exc:
                    status_code = exc.response.status_code

                    print(
                        f"[AI] HTTP failure"
                        f" | Agent: {prompt_key}"
                        f" | Model: {model}"
                        f" | API key: {key_index + 1}"
                        f" | HTTP: {status_code}"
                        f" | Response: {exc.response.text[:1000]}"
                    )

                    last_error = exc

                except (httpx.TimeoutException, httpx.RequestError) as exc:
                    print(
                        f"[AI] Connection failure"
                        f" | Agent: {prompt_key}"
                        f" | Model: {model}"
                        f" | API key: {key_index + 1}"
                        f" | Error: {exc}"
                    )

                    last_error = exc

                except (OpenRouterError, KeyError, TypeError, ValueError) as exc:
                    print(
                        f"[AI] Invalid response"
                        f" | Agent: {prompt_key}"
                        f" | Model: {model}"
                        f" | API key: {key_index + 1}"
                        f" | Error: {exc}"
                    )

                    last_error = exc

                if key_index < len(api_keys) - 1:
                    print(
                        f"[AI] Retrying same model with next API key"
                        f" | Agent: {prompt_key}"
                        f" | Model: {model}"
                    )

            if not model_succeeded and model_index < len(model_ladder) - 1:
                print(
                    f"[AI] Both API keys failed"
                    f" | Moving to next model"
                    f" | Agent: {prompt_key}"
                    f" | Next model: {model_ladder[model_index + 1]}"
                )

    print(
        f"[AI] All configured models and API keys failed"
        f" | Agent: {prompt_key}"
    )

    raise OpenRouterError(
        "All configured AI models and API keys failed. "
        "Please try again shortly."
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
