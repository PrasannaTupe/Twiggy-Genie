import json
import logging
from typing import Any, Literal

from fastapi import HTTPException

from app.repositories import conversation_repository


logger = logging.getLogger(__name__)

MessageRole = Literal["user", "assistant", "tool", "system"]


def start_conversation(
    user_id: str,
    title: str | None = None,
    channel: str = "web",
) -> dict[str, Any]:
    if channel not in {"web", "mcp", "evaluation"}:
        raise ValueError("Invalid conversation channel.")

    try:
        return conversation_repository.create_conversation(
            user_id=user_id,
            title=title,
            channel=channel,
        )
    except Exception as exc:
        logger.exception("Could not create conversation.")
        raise HTTPException(
            status_code=500,
            detail="Could not create conversation.",
        ) from exc


def get_user_conversation(
    conversation_id: str,
    user_id: str,
) -> dict[str, Any]:
    try:
        conversation = conversation_repository.get_conversation(
            conversation_id=conversation_id,
            user_id=user_id,
        )
    except Exception as exc:
        logger.exception("Could not retrieve conversation.")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve conversation.",
        ) from exc

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    return conversation


def save_message(
    conversation_id: str,
    user_id: str,
    role: MessageRole,
    content: str | None,
    tool_name: str | None = None,
    tool_call_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    get_user_conversation(
        conversation_id=conversation_id,
        user_id=user_id,
    )

    if role == "tool" and not tool_name:
        raise ValueError("Tool messages require a tool_name.")

    try:
        return conversation_repository.create_chat_message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            metadata=metadata,
        )
    except Exception as exc:
        logger.exception("Could not save conversation message.")
        raise HTTPException(
            status_code=500,
            detail="Could not save conversation message.",
        ) from exc


def save_tool_result(
    conversation_id: str,
    user_id: str,
    tool_name: str,
    result: dict[str, Any],
) -> dict[str, Any]:
    return save_message(
        conversation_id=conversation_id,
        user_id=user_id,
        role="tool",
        tool_name=tool_name,
        content=json.dumps(result, ensure_ascii=False, default=str),
        metadata={
            "success": result.get("success", False),
        },
    )


def get_recent_ai_history(
    conversation_id: str,
    user_id: str,
    max_exchanges: int = 5,
) -> list[dict[str, str]]:
    """
    Return the latest user exchanges in chronological order.

    Tool messages are represented as assistant context messages so
    the AI can understand previous tool results without relying on
    OpenAI's native tool-call protocol.
    """
    if max_exchanges < 1:
        raise ValueError("max_exchanges must be at least 1.")

    get_user_conversation(
        conversation_id=conversation_id,
        user_id=user_id,
    )

    try:
        messages = conversation_repository.list_recent_messages(
            conversation_id=conversation_id,
            limit=50,
        )
    except Exception as exc:
        logger.exception("Could not retrieve conversation history.")
        raise HTTPException(
            status_code=500,
            detail="Could not retrieve conversation history.",
        ) from exc

    user_message_indices = [
        index
        for index, message in enumerate(messages)
        if message.get("role") == "user"
    ]

    if len(user_message_indices) > max_exchanges:
        start_index = user_message_indices[-max_exchanges]
        messages = messages[start_index:]

    history: list[dict[str, str]] = []

    for message in messages:
        role = message.get("role")
        content = message.get("content") or ""

        if role in {"user", "assistant"}:
            history.append({
                "role": role,
                "content": content,
            })

        elif role == "tool":
            tool_name = message.get("tool_name") or "backend_tool"

            history.append({
                "role": "assistant",
                "content": (
                    f"Previous backend tool result ({tool_name}):\n"
                    f"{content}"
                ),
            })

    return history