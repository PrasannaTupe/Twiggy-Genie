
import pytest

from app.services.ai_gateway import (
    call_ai,
    get_system_prompt,
)


@pytest.mark.anyio
async def test_gateway_prompt_retrieval():
    content, version = await get_system_prompt("gateway_test")

    assert content
    assert version == 1


@pytest.mark.anyio
async def test_gateway_openrouter_call():
    result = await call_ai(
        prompt_key="gateway_test",
        messages=[
            {
                "role": "user",
                "content": "Say hello in one sentence.",
            }
        ],
    )

    assert result.content
    assert result.prompt_key == "gateway_test"
    assert result.prompt_version == 1
    assert result.model
