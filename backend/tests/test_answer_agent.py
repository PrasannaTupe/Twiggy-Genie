import pytest

from app.services import answer_agent


@pytest.mark.anyio
async def test_answer_agent_uses_backend_results(monkeypatch):
    async def fake_call_ai(**kwargs):
        assert kwargs["prompt_key"] == "answer_agent"
        assert kwargs["temperature"] == 0.3

        messages = kwargs["messages"]
        context = messages[-2]["content"]

        assert "Paneer Tikka" in context
        assert "tool_results" in context
        assert messages[-1]["content"] == "Find vegetarian dishes."

        return type(
            "Completion",
            (),
            {"content": "I found Paneer Tikka for you."},
        )()

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    result = await answer_agent.generate_answer(
        user_message="Find vegetarian dishes.",
        tool_results=[
            {
                "success": True,
                "tool_name": "search_dishes",
                "data": [
                    {"name": "Paneer Tikka", "price": 220},
                ],
            }
        ],
    )

    assert result == "I found Paneer Tikka for you."


@pytest.mark.anyio
async def test_answer_agent_includes_conversation_history(monkeypatch):
    async def fake_call_ai(**kwargs):
        messages = kwargs["messages"]

        assert messages[0] == {
            "role": "user",
            "content": "Show me restaurants in Pune.",
        }
        assert messages[1] == {
            "role": "assistant",
            "content": "Do you have a cuisine preference?",
        }
        assert messages[-1]["content"] == "Anything is fine."

        return type(
            "Completion",
            (),
            {"content": "Here are some restaurants in Pune."},
        )()

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    result = await answer_agent.generate_answer(
        user_message="Anything is fine.",
        conversation_history=[
            {
                "role": "user",
                "content": "Show me restaurants in Pune.",
            },
            {
                "role": "assistant",
                "content": "Do you have a cuisine preference?",
            },
        ],
    )

    assert result == "Here are some restaurants in Pune."


@pytest.mark.anyio
async def test_answer_agent_includes_guidance(monkeypatch):
    async def fake_call_ai(**kwargs):
        context = kwargs["messages"][-2]["content"]

        assert "Which restaurant would you like?" in context

        return type(
            "Completion",
            (),
            {"content": "Which restaurant would you like?"},
        )()

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    result = await answer_agent.generate_answer(
        user_message="Show me its menu.",
        guidance="Which restaurant would you like?",
    )

    assert result == "Which restaurant would you like?"


@pytest.mark.anyio
async def test_answer_agent_rejects_empty_response(monkeypatch):
    async def fake_call_ai(**kwargs):
        return type("Completion", (), {"content": "   "})()

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    with pytest.raises(answer_agent.AnswerError):
        await answer_agent.generate_answer("Hello")


@pytest.mark.anyio
async def test_answer_agent_handles_gateway_error(monkeypatch):
    async def fake_call_ai(**kwargs):
        raise answer_agent.AIGatewayError("Gateway unavailable")

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    with pytest.raises(answer_agent.AnswerError):
        await answer_agent.generate_answer("Hello")


def test_answer_agent_rejects_empty_user_message():
    with pytest.raises(ValueError):
        import asyncio
        asyncio.run(answer_agent.generate_answer("   "))