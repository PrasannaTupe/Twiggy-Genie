
import pytest

from app.services import answer_agent
from app.services.ai_gateway import AIGatewayError


@pytest.mark.anyio
async def test_answer_agent_uses_correct_prompt_and_tool_results(monkeypatch):
    async def fake_call_ai(**kwargs):
        assert kwargs["prompt_key"] == "answer_agent"
        assert kwargs["temperature"] == 0.3

        messages = kwargs["messages"]

        assert messages[-1]["content"] == "Find vegetarian dishes."
        assert "Paneer Tikka" in messages[0]["content"]
        assert "success" in messages[0]["content"]

        return type(
            "Completion",
            (),
            {"content": "I found Paneer Tikka for you!"},
        )()

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    result = await answer_agent.generate_answer(
        user_message="Find vegetarian dishes.",
        tool_results=[
            {
                "success": True,
                "tool_name": "search_dishes",
                "data": [{"name": "Paneer Tikka", "price": 250}],
            }
        ],
    )

    assert result == "I found Paneer Tikka for you!"


@pytest.mark.anyio
async def test_answer_agent_includes_conversation_history(monkeypatch):
    async def fake_call_ai(**kwargs):
        messages = kwargs["messages"]

        assert messages[1] == {
            "role": "user",
            "content": "Find vegetarian food.",
        }
        assert messages[2] == {
            "role": "assistant",
            "content": "Any particular cuisine?",
        }
        assert messages[3]["content"] == "Indian food."

        return type(
            "Completion",
            (),
            {"content": "Here are some Indian vegetarian options."},
        )()

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    result = await answer_agent.generate_answer(
        user_message="Indian food.",
        conversation_history=[
            {
                "role": "user",
                "content": "Find vegetarian food.",
            },
            {
                "role": "assistant",
                "content": "Any particular cuisine?",
            },
        ],
    )

    assert result == "Here are some Indian vegetarian options."


@pytest.mark.anyio
async def test_answer_agent_includes_interpretation_message(monkeypatch):
    async def fake_call_ai(**kwargs):
        assert "Which restaurant would you like?" in (
            kwargs["messages"][0]["content"]
        )

        return type(
            "Completion",
            (),
            {"content": "Which restaurant would you like?"},
        )()

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    result = await answer_agent.generate_answer(
        user_message="Show me its menu.",
        interpretation_message="Which restaurant would you like?",
    )

    assert result == "Which restaurant would you like?"


@pytest.mark.anyio
async def test_answer_agent_handles_gateway_error(monkeypatch):
    async def fake_call_ai(**kwargs):
        raise AIGatewayError("OpenRouter unavailable")

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    with pytest.raises(answer_agent.AnswerAgentError):
        await answer_agent.generate_answer(
            user_message="Show me restaurants."
        )


@pytest.mark.anyio
async def test_answer_agent_rejects_empty_response(monkeypatch):
    async def fake_call_ai(**kwargs):
        return type(
            "Completion",
            (),
            {"content": "   "},
        )()

    monkeypatch.setattr(answer_agent, "call_ai", fake_call_ai)

    with pytest.raises(answer_agent.AnswerAgentError):
        await answer_agent.generate_answer(
            user_message="Show me restaurants."
        )


@pytest.mark.anyio
async def test_answer_agent_rejects_empty_user_message():
    with pytest.raises(ValueError):
        await answer_agent.generate_answer("   ")
