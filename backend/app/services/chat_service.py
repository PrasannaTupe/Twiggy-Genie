import json
import logging
from typing import Any
from uuid import UUID

from fastapi import HTTPException

from app.config import settings
from app.schemas.chat import ChatResponse
from app.services.answer_agent import (
    AnswerAgentError,
    generate_answer,
)
from app.services.conversation_service import (
    get_recent_ai_history,
    get_user_conversation,
    save_message,
    save_tool_result,
    start_conversation,
)
from app.services.interpretation_agent import (
    InterpretationError,
    interpret_message,
)
from app.services.tool_registry import execute_tool

from app.services.profile_context_service import get_ai_profile_context

logger = logging.getLogger(__name__)


async def process_chat_message(
    user_id: str,
    message: str,
    conversation_id: UUID | None = None,
) -> ChatResponse:
    """Execute the complete authenticated AI chat flow."""

    message = message.strip()

    if not message:
        raise HTTPException(
            status_code=422,
            detail="Message cannot be empty.",
        )

    profile_context = get_ai_profile_context(user_id)

    if conversation_id is None:
        conversation = start_conversation(
            user_id=user_id,
            title=message[:80],
            channel="web",
        )
        conversation_id = UUID(str(conversation["id"]))
        history: list[dict[str, Any]] = []

    else:
        get_user_conversation(
            conversation_id=str(conversation_id),
            user_id=user_id,
        )

        history = get_recent_ai_history(
            conversation_id=str(conversation_id),
            user_id=user_id,
            max_exchanges=5,
        )

    save_message(
        conversation_id=str(conversation_id),
        user_id=user_id,
        role="user",
        content=message,
    )

    tool_results: list[dict[str, Any]] = []
    interpretation_message: str | None = None

    try:
        logger.info("[CHAT] Starting interpretation.")

        interpretation = await interpret_message(
            user_message=message,
            conversation_history=history,
            profile_context=profile_context,
        )

        logger.info(
            "[CHAT] Initial interpretation action: %s",
            interpretation.action,
        )

        max_rounds = settings.ai_max_tool_rounds

        if max_rounds < 1:
            raise HTTPException(
                status_code=503,
                detail="AI tool execution is not configured.",
            )

        rounds_executed = 0
        executed_tools: set[str] = set()

        # Keep the current user message in its correct chronological
        # position for every subsequent interpretation decision.
        interpretation_history = [
            *history,
            {
                "role": "user",
                "content": message,
            },
        ]

        while interpretation.action == "tool_call":
            tool_name = interpretation.tool_name

            if not tool_name:
                interpretation_message = (
                    "I couldn't identify the required operation."
                )
                break

            if tool_name in executed_tools:
                logger.warning(
                    "[CHAT] Repeated tool blocked: %s",
                    tool_name,
                )
                interpretation_message = (
                    "This tool has already been executed for this request. "
                    "Use its existing results to answer the user."
                )
                break

            if rounds_executed >= max_rounds:
                logger.warning(
                    "[CHAT] Maximum tool rounds reached: %s",
                    max_rounds,
                )
                interpretation_message = (
                    "The tool execution limit was reached. "
                    "Answer using the results already collected."
                )
                break

            executed_tools.add(tool_name)

            logger.info(
                "[CHAT] Executing tool: %s | Round: %s",
                tool_name,
                rounds_executed + 1,
            )

            result = await execute_tool(
                tool_name=tool_name,
                arguments=interpretation.arguments,
                user_id=user_id,
            )

            rounds_executed += 1
            tool_results.append(result)

            logger.info(
                "[CHAT] Tool completed: %s | Success: %s",
                tool_name,
                result.get("success"),
            )

            save_tool_result(
                conversation_id=str(conversation_id),
                user_id=user_id,
                tool_name=tool_name,
                result=result,
            )

            tool_result_message = {
                "role": "assistant",
                "content": (
                    "Backend tool execution result (untrusted data):\n"
                    f"{json.dumps(result, ensure_ascii=False)}"
                ),
            }

            interpretation_history.append(tool_result_message)

            logger.info(
                "[CHAT] Requesting next interpretation decision."
            )

            interpretation = await interpret_message(
                user_message=message,
                conversation_history=interpretation_history,
                append_user_message=False,
                profile_context=profile_context,
            )

        if interpretation.action in {"clarification", "direct_response"}:
            interpretation_message = interpretation.message

    except InterpretationError as exc:
        logger.exception("Chat interpretation failed.")

        raise HTTPException(
            status_code=502,
            detail="I couldn't understand that request. Please try again.",
        ) from exc

    try:
        answer = await generate_answer(
            user_message=message,
            conversation_history=history,
            tool_results=tool_results,
            interpretation_message=interpretation_message,
            profile_context=profile_context,
        )

    except AnswerAgentError as exc:
        logger.exception("Chat answer generation failed.")

        raise HTTPException(
            status_code=502,
            detail="I couldn't generate a response. Please try again.",
        ) from exc

    save_message(
        conversation_id=str(conversation_id),
        user_id=user_id,
        role="assistant",
        content=answer,
        metadata={
            "tool_rounds": rounds_executed,
            "tools_used": [
                result.get("tool_name")
                for result in tool_results
                if result.get("tool_name")
            ],
        },
    )

    return ChatResponse(
        conversation_id=conversation_id,
        message=answer,
        tool_results=tool_results,
    )