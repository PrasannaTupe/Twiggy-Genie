import json

import pytest
from fastapi import HTTPException

from app.services import conversation_service


USER_ID = "user_test_123"
CONVERSATION_ID = "conversation_test_123"


def test_start_conversation(monkeypatch):
    expected = {
        "id": CONVERSATION_ID,
        "user_id": USER_ID,
        "channel": "web",
    }

    def fake_create(**kwargs):
        assert kwargs["user_id"] == USER_ID
        assert kwargs["channel"] == "web"
        return expected

    monkeypatch.setattr(
        conversation_service.conversation_repository,
        "create_conversation",
        fake_create,
    )

    result = conversation_service.start_conversation(USER_ID)

    assert result == expected


def test_start_conversation_rejects_invalid_channel():
    with pytest.raises(ValueError):
        conversation_service.start_conversation(
            user_id=USER_ID,
            channel="invalid",
        )


def test_get_user_conversation_not_found(monkeypatch):
    monkeypatch.setattr(
        conversation_service.conversation_repository,
        "get_conversation",
        lambda **kwargs: None,
    )

    with pytest.raises(HTTPException) as exc:
        conversation_service.get_user_conversation(
            CONVERSATION_ID,
            USER_ID,
        )

    assert exc.value.status_code == 404


def test_save_message_checks_conversation_ownership(monkeypatch):
    monkeypatch.setattr(
        conversation_service,
        "get_user_conversation",
        lambda **kwargs: {
            "id": CONVERSATION_ID,
            "user_id": USER_ID,
        },
    )

    def fake_create_message(**kwargs):
        assert kwargs["role"] == "user"
        assert kwargs["content"] == "Hello!"
        return {"id": "message_1", **kwargs}

    monkeypatch.setattr(
        conversation_service.conversation_repository,
        "create_chat_message",
        fake_create_message,
    )

    result = conversation_service.save_message(
        conversation_id=CONVERSATION_ID,
        user_id=USER_ID,
        role="user",
        content="Hello!",
    )

    assert result["content"] == "Hello!"


def test_save_tool_result(monkeypatch):
    monkeypatch.setattr(
        conversation_service,
        "get_user_conversation",
        lambda **kwargs: {"id": CONVERSATION_ID},
    )

    def fake_create_message(**kwargs):
        return kwargs

    monkeypatch.setattr(
        conversation_service.conversation_repository,
        "create_chat_message",
        fake_create_message,
    )

    tool_result = {
        "success": True,
        "tool_name": "search_dishes",
        "data": [{"name": "Paneer Tikka"}],
    }

    result = conversation_service.save_tool_result(
        conversation_id=CONVERSATION_ID,
        user_id=USER_ID,
        tool_name="search_dishes",
        result=tool_result,
    )

    assert result["role"] == "tool"
    assert result["tool_name"] == "search_dishes"
    assert json.loads(result["content"]) == tool_result
    assert result["metadata"]["success"] is True


def test_tool_message_requires_tool_name(monkeypatch):
    monkeypatch.setattr(
        conversation_service,
        "get_user_conversation",
        lambda **kwargs: {"id": CONVERSATION_ID},
    )

    with pytest.raises(ValueError):
        conversation_service.save_message(
            conversation_id=CONVERSATION_ID,
            user_id=USER_ID,
            role="tool",
            content="Tool output",
        )


def test_recent_history_uses_latest_five_exchanges(monkeypatch):
    messages = []

    for index in range(1, 7):
        messages.extend([
            {
                "role": "user",
                "content": f"Question {index}",
            },
            {
                "role": "assistant",
                "content": f"Answer {index}",
            },
        ])

    monkeypatch.setattr(
        conversation_service,
        "get_user_conversation",
        lambda **kwargs: {"id": CONVERSATION_ID},
    )

    monkeypatch.setattr(
        conversation_service.conversation_repository,
        "list_recent_messages",
        lambda **kwargs: messages,
    )

    history = conversation_service.get_recent_ai_history(
        conversation_id=CONVERSATION_ID,
        user_id=USER_ID,
        max_exchanges=5,
    )

    assert len(history) == 10
    assert history[0]["content"] == "Question 2"
    assert history[-1]["content"] == "Answer 6"


def test_recent_history_converts_tool_messages(monkeypatch):
    messages = [
        {
            "role": "user",
            "content": "Find vegetarian dishes.",
        },
        {
            "role": "tool",
            "tool_name": "search_dishes",
            "content": '{"success": true, "data": []}',
        },
        {
            "role": "assistant",
            "content": "I could not find matching dishes.",
        },
    ]

    monkeypatch.setattr(
        conversation_service,
        "get_user_conversation",
        lambda **kwargs: {"id": CONVERSATION_ID},
    )

    monkeypatch.setattr(
        conversation_service.conversation_repository,
        "list_recent_messages",
        lambda **kwargs: messages,
    )

    history = conversation_service.get_recent_ai_history(
        conversation_id=CONVERSATION_ID,
        user_id=USER_ID,
    )

    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"
    assert "search_dishes" in history[1]["content"]
    assert history[2]["role"] == "assistant"


def test_recent_history_rejects_invalid_exchange_count():
    with pytest.raises(ValueError):
        conversation_service.get_recent_ai_history(
            conversation_id=CONVERSATION_ID,
            user_id=USER_ID,
            max_exchanges=0,
        )