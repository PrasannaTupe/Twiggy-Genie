from uuid import UUID

import pytest

from app.schemas.ai import InterpretationResult
from app.services import chat_service


USER_ID = "user_test_123"
CONVERSATION_ID = UUID("00000000-0000-0000-0000-000000000001")


@pytest.mark.anyio
async def test_new_chat_direct_response(monkeypatch):
    saved_messages = []

    monkeypatch.setattr(
        chat_service,
        "start_conversation",
        lambda **kwargs: {
            "id": str(CONVERSATION_ID),
            "user_id": USER_ID,
        },
    )

    monkeypatch.setattr(
        chat_service,
        "save_message",
        lambda **kwargs: saved_messages.append(kwargs),
    )

    async def fake_interpret(**kwargs):
        return InterpretationResult(
            action="direct_response",
            message="Hello! How can I help?",
        )

    async def fake_answer(**kwargs):
        assert kwargs["user_message"] == "Hello"
        assert kwargs["interpretation_message"] == "Hello! How can I help?"
        return "Hello! How can I help?"

    monkeypatch.setattr(
        chat_service,
        "interpret_message",
        fake_interpret,
    )
    monkeypatch.setattr(
        chat_service,
        "generate_answer",
        fake_answer,
    )

    result = await chat_service.process_chat_message(
        user_id=USER_ID,
        message="Hello",
    )

    assert result.conversation_id == CONVERSATION_ID
    assert result.message == "Hello! How can I help?"
    assert result.tool_results == []
    assert len(saved_messages) == 2
    assert saved_messages[0]["role"] == "user"
    assert saved_messages[1]["role"] == "assistant"


@pytest.mark.anyio
async def test_chat_executes_tool_and_saves_result(monkeypatch):
    saved_tool_results = []
    saved_messages = []
    interpretation_calls = 0

    monkeypatch.setattr(
        chat_service,
        "start_conversation",
        lambda **kwargs: {
            "id": str(CONVERSATION_ID),
            "user_id": USER_ID,
        },
    )

    monkeypatch.setattr(
        chat_service,
        "save_message",
        lambda **kwargs: saved_messages.append(kwargs),
    )

    monkeypatch.setattr(
        chat_service,
        "save_tool_result",
        lambda **kwargs: saved_tool_results.append(kwargs),
    )

    async def fake_interpret(**kwargs):
        nonlocal interpretation_calls
        interpretation_calls += 1

        if interpretation_calls == 1:
            return InterpretationResult(
                action="tool_call",
                tool_name="search_dishes",
                arguments={"veg_type": "veg"},
            )

        return InterpretationResult(
            action="direct_response",
            message="I found vegetarian dishes.",
        )

    async def fake_execute_tool(**kwargs):
        assert kwargs["user_id"] == USER_ID
        assert kwargs["tool_name"] == "search_dishes"

        return {
            "success": True,
            "tool_name": "search_dishes",
            "data": [{"name": "Paneer Tikka"}],
        }

    async def fake_answer(**kwargs):
        assert len(kwargs["tool_results"]) == 1
        assert kwargs["tool_results"][0]["success"] is True
        return "I found Paneer Tikka for you."

    monkeypatch.setattr(
        chat_service,
        "interpret_message",
        fake_interpret,
    )
    monkeypatch.setattr(
        chat_service,
        "execute_tool",
        fake_execute_tool,
    )
    monkeypatch.setattr(
        chat_service,
        "generate_answer",
        fake_answer,
    )

    result = await chat_service.process_chat_message(
        user_id=USER_ID,
        message="Find vegetarian dishes.",
    )

    assert result.message == "I found Paneer Tikka for you."
    assert len(result.tool_results) == 1
    assert len(saved_tool_results) == 1
    assert interpretation_calls == 2
    assert saved_messages[-1]["role"] == "assistant"


@pytest.mark.anyio
async def test_chat_rejects_empty_message():
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        await chat_service.process_chat_message(
            user_id=USER_ID,
            message="   ",
        )

    assert exc.value.status_code == 422


@pytest.mark.anyio
async def test_chat_checks_existing_conversation_ownership(monkeypatch):
    from fastapi import HTTPException

    def fake_get_conversation(**kwargs):
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        )

    monkeypatch.setattr(
        chat_service,
        "get_user_conversation",
        fake_get_conversation,
    )

    with pytest.raises(HTTPException) as exc:
        await chat_service.process_chat_message(
            user_id=USER_ID,
            message="Hello",
            conversation_id=CONVERSATION_ID,
        )

    assert exc.value.status_code == 404


@pytest.mark.anyio
async def test_chat_handles_interpretation_failure(monkeypatch):
    from fastapi import HTTPException
    from app.services.interpretation_agent import InterpretationError

    monkeypatch.setattr(
        chat_service,
        "start_conversation",
        lambda **kwargs: {"id": str(CONVERSATION_ID)},
    )
    monkeypatch.setattr(
        chat_service,
        "save_message",
        lambda **kwargs: {},
    )

    async def fake_interpret(**kwargs):
        raise InterpretationError("AI unavailable")

    monkeypatch.setattr(
        chat_service,
        "interpret_message",
        fake_interpret,
    )

    with pytest.raises(HTTPException) as exc:
        await chat_service.process_chat_message(
            user_id=USER_ID,
            message="Find restaurants.",
        )

    assert exc.value.status_code == 502