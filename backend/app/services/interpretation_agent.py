import json
import logging
from typing import Any

from pydantic import ValidationError

from app.schemas.ai import InterpretationResult
from app.services.ai_gateway import (
    AIGatewayError,
    call_ai,
)
from app.services.tool_registry import get_tool_catalogue


logger = logging.getLogger(__name__)


class InterpretationError(Exception):
    """Raised when the interpretation agent cannot produce valid output."""


async def interpret_message(
    user_message: str,
    conversation_history: list[dict[str, Any]] | None = None,
) -> InterpretationResult:
    """
    Interpret a user's message and return a validated decision.

    conversation_history contains previous messages in OpenAI format.
    The current user message is appended here.

    The available backend tools are supplied dynamically from the
    registered tool catalogue.
    """
    user_message = user_message.strip()

    if not user_message:
        raise ValueError("User message cannot be empty.")

    tool_catalogue = get_tool_catalogue()

    tool_context = (
        "Available backend tools and their argument contracts:\n"
        f"{json.dumps(tool_catalogue, ensure_ascii=False)}\n\n"
        "You may select only a tool listed above. "
        "Follow its argument schema exactly. "
        "Never invent tools or argument fields."
    )

    messages = [
        {
            "role": "system",
            "content": tool_context,
        },
        *(conversation_history or []),
        {
            "role": "user",
            "content": user_message,
        },
    ]

    try:
        completion = await call_ai(
            prompt_key="interpretation_agent",
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
    except AIGatewayError as exc:
        raise InterpretationError(
            "Could not interpret the user's message."
        ) from exc

    try:
        raw_result = json.loads(completion.content)
        result = InterpretationResult.model_validate(raw_result)

        return result

    except (json.JSONDecodeError, ValidationError) as exc:
        logger.warning(
            "Interpretation Agent returned invalid JSON or contract data: %s",
            str(exc),
        )

        raise InterpretationError(
            "The AI returned an invalid interpretation. Please try again."
        ) from exc