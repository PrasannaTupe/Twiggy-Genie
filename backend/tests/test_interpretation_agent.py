import json

import pytest

from app.schemas.ai import InterpretationResult
from app.services import interpretation_agent


@pytest.mark.anyio
async def test_interpretation_tool_call(monkeypatch):
    expected_catalogue = [
        {
            "tool_name": "search_dishes",
            "description": "Search available dishes.",
            "arguments_schema": {
                "type": "object",
                "properties": {
                    "veg_type": {"type": "string"},
                },
            },
        }
    ]

    monkeypatch.setattr(
        interpretation_agent,
        "get_tool_catalogue",
        lambda: expected_catalogue,
    )

    async def fake_call_ai(**kwargs):
        assert kwargs["prompt_key"] == "interpretation_agent"
        assert kwargs["response_format"] == {"type": "json_object"}

        messages = kwargs["messages"]
        tool_context = messages[0]["content"]

        assert "search_dishes" in tool_context
        assert "arguments_schema" in tool_context
        assert messages[-1]["content"] == (
            "Find vegetarian dishes under 300."
        )

        return type(
            "Completion",
            (),
            {
                "content": json.dumps({
                    "action": "tool_call",
                    "tool_name": "search_dishes",
                    "arguments": {
                        "veg_type": "veg",
                        "max_price": 300,
                    },
                    "message": None,
                })
            },
        )()

    monkeypatch.setattr(
        interpretation_agent,
        "call_ai",
        fake_call_ai,
    )

    result = await interpretation_agent.interpret_message(
        "Find vegetarian dishes under 300."
    )

    assert result.action == "tool_call"
    assert result.tool_name == "search_dishes"
    assert result.arguments["max_price"] == 300


@pytest.mark.anyio
async def test_interpretation_includes_conversation_history(monkeypatch):
    monkeypatch.setattr(
        interpretation_agent,
        "get_tool_catalogue",
        lambda: [],
    )

    async def fake_call_ai(**kwargs):
        messages = kwargs["messages"]

        assert messages[0]["role"] == "system"
        assert messages[1] == {
            "role": "user",
            "content": "Show me vegetarian food.",
        }
        assert messages[2] == {
            "role": "assistant",
            "content": "Are you looking for a particular restaurant?",
        }
        assert messages[3] == {
            "role": "user",
            "content": "No, anywhere in Pune.",
        }

        return type(
            "Completion",
            (),
            {
                "content": json.dumps({
                    "action": "tool_call",
                    "tool_name": "search_restaurants",
                    "arguments": {"city": "Pune"},
                    "message": None,
                })
            },
        )()

    monkeypatch.setattr(
        interpretation_agent,
        "call_ai",
        fake_call_ai,
    )

    result = await interpretation_agent.interpret_message(
        "No, anywhere in Pune.",
        conversation_history=[
            {
                "role": "user",
                "content": "Show me vegetarian food.",
            },
            {
                "role": "assistant",
                "content": "Are you looking for a particular restaurant?",
            },
        ],
    )

    assert result.action == "tool_call"
    assert result.tool_name == "search_restaurants"


@pytest.mark.anyio
async def test_interpretation_clarification(monkeypatch):
    monkeypatch.setattr(
        interpretation_agent,
        "get_tool_catalogue",
        lambda: [],
    )

    async def fake_call_ai(**kwargs):
        return type(
            "Completion",
            (),
            {
                "content": json.dumps({
                    "action": "clarification",
                    "tool_name": None,
                    "arguments": {},
                    "message": "Which restaurant would you like?",
                })
            },
        )()

    monkeypatch.setattr(
        interpretation_agent,
        "call_ai",
        fake_call_ai,
    )

    result = await interpretation_agent.interpret_message(
        "Show me its menu."
    )

    assert result.action == "clarification"
    assert result.message == "Which restaurant would you like?"


def test_interpretation_rejects_invalid_tool_call():
    with pytest.raises(ValueError):
        InterpretationResult(
            action="tool_call",
            tool_name=None,
            arguments={},
            message=None,
        )


def test_interpretation_rejects_extra_fields():
    with pytest.raises(ValueError):
        InterpretationResult(
            action="direct_response",
            tool_name=None,
            arguments={},
            message="Hello!",
            extra_field="not allowed",
        )