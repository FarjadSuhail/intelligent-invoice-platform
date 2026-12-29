import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from ollama import ChatResponse, ResponseError
from pydantic import ValidationError

from intelligent_invoice_platform.gateway.exceptions import (
    InvalidProviderResponseError,
    ProviderError,
)
from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.schemas import (
    LLMRequest,
    LLMResponse,
    Message,
    ToolCall,
)
from intelligent_invoice_platform.tools.definitions import INVOICE_TOOLS

USER = Message(role="user", content="Check supplier")
CALL = ToolCall(name="lookup_supplier", arguments={"supplier_name": "Muster GmbH"})
SECOND = ToolCall(
    name="lookup_purchase_order",
    arguments={"purchase_order_number": "PO-1"},
    id="internal",
)


@pytest.fixture
def provider():
    with patch(
        "intelligent_invoice_platform.gateway.providers.ollama_provider.AsyncClient"
    ) as client:
        client.return_value.chat = AsyncMock()
        yield OllamaProvider()


@pytest.mark.parametrize("calls", [[CALL], [CALL, SECOND]])
def test_assistant_translation(calls):
    message = Message(role="assistant", content="", tool_calls=calls)
    assert OllamaProvider._to_ollama_message(message).model_dump(exclude_none=True) == {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {"function": {"name": c.name, "arguments": c.arguments}} for c in calls
        ],
    }


def test_result_translation():
    result = Message(
        role="tool", content="{}", tool_name=CALL.name, tool_call_id="internal"
    )
    assert OllamaProvider._to_ollama_message(result).model_dump(exclude_none=True) == {
        "role": "tool",
        "content": "{}",
        "tool_name": CALL.name,
    }


def generate(provider, **kwargs):
    return asyncio.run(
        provider.generate(LLMRequest(model="test", messages=[USER], **kwargs))
    )


@pytest.mark.parametrize("schema", [None, {"type": "object"}])
@pytest.mark.parametrize("calls", [None, []])
def test_text_and_format(provider, schema, calls):
    chat = provider._client.chat
    chat.return_value = ChatResponse.model_validate(
        {
            "model": "test",
            "message": {"role": "assistant", "content": "{}", "tool_calls": calls},
            "prompt_eval_count": 4,
            "eval_count": 2,
            "done_reason": "stop",
        }
    )
    response = generate(
        provider, response_schema=schema, generation_config={"top_k": 3}
    )
    assert response.content == "{}" and response.tool_calls == []
    assert response.usage.total_tokens == 6 and response.finish_reason == "stop"
    args = chat.await_args.kwargs
    assert args["messages"][0].model_dump(exclude_none=True) == {
        "role": "user",
        "content": "Check supplier",
    }
    assert (
        args["format"] == schema and args["tools"] is None and args["stream"] is False
    )
    assert args["options"] == {
        "top_k": 3,
        "temperature": 0,
        "top_p": 1,
        "num_predict": 1000,
    }


@pytest.mark.parametrize("content", ["", None, "Checking"])
@pytest.mark.parametrize("calls", [[CALL], [CALL, SECOND]])
def test_native_calls(provider, content, calls):
    chat = provider._client.chat
    chat.return_value = ChatResponse.model_validate(
        {
            "model": "test",
            "message": {
                "role": "assistant",
                "content": content,
                "tool_calls": [
                    {"function": {"name": c.name, "arguments": c.arguments}}
                    for c in calls
                ],
            },
        }
    )
    response = generate(provider, tools=INVOICE_TOOLS)
    assert chat.await_args.kwargs["tools"] == INVOICE_TOOLS
    assert response.content == (content or "")
    assert response.tool_calls == [c.model_copy(update={"id": None}) for c in calls]


def test_mixed_modes(provider):
    with pytest.raises(ProviderError):
        generate(provider, tools=INVOICE_TOOLS, response_schema={})
    provider._client.chat.assert_not_awaited()


def test_invalid_native_name(provider):
    provider._client.chat.return_value = ChatResponse.model_validate(
        {
            "message": {
                "role": "assistant",
                "tool_calls": [{"function": {"name": " ", "arguments": {}}}],
            }
        }
    )
    with pytest.raises(InvalidProviderResponseError):
        generate(provider, tools=INVOICE_TOOLS)


def test_sdk_parse_error(provider):
    with pytest.raises(ValidationError) as error:
        ChatResponse.model_validate(
            {"message": {"role": "assistant", "tool_calls": [{}]}}
        )
    provider._client.chat.side_effect = error.value
    with pytest.raises(InvalidProviderResponseError):
        generate(provider, tools=INVOICE_TOOLS)


def test_unsupported_model(provider):
    provider._client.chat.side_effect = ResponseError("tools unsupported", 400)
    with pytest.raises(ProviderError) as error:
        generate(provider, tools=INVOICE_TOOLS)
    assert isinstance(error.value.__cause__, ResponseError)


@pytest.mark.parametrize(
    "fields",
    [
        {"role": "assistant", "content": " "},
        {"role": "user", "content": "x", "tool_calls": [CALL]},
        {"role": "system", "content": "x", "tool_name": "name"},
        {"role": "assistant", "content": "x", "tool_call_id": "id"},
        {"role": "tool", "content": "x"},
        {"role": "tool", "content": "x", "tool_name": " "},
        {"role": "tool", "content": "x", "tool_name": "name", "tool_call_id": " "},
    ],
)
def test_invalid_message(fields):
    with pytest.raises(ValidationError):
        Message(**fields)


@pytest.mark.parametrize("name,arguments", [(" ", {}), ("lookup", [])])
def test_invalid_call(name, arguments):
    with pytest.raises(ValidationError):
        ToolCall(name=name, arguments=arguments)


def test_defaults():
    assert CALL.id is None
    fields = {"content": "x", "model": "test", "provider": "test", "latency_ms": 1}
    first = LLMResponse(**fields)
    first.tool_calls.append(CALL)
    assert LLMResponse(**fields).tool_calls == []
