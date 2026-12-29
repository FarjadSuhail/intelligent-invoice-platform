import asyncio
import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from intelligent_invoice_platform.gateway.exceptions import ProviderError
from intelligent_invoice_platform.gateway.schemas import (
    GenerationConfig,
    LLMRequest,
    Message,
    ToolCall,
)
from intelligent_invoice_platform.tools import INVOICE_TOOLS
from intelligent_invoice_platform.tools.schemas import LookupSupplierArguments

with patch.dict(os.environ, LITELLM_LOCAL_MODEL_COST_MAP="True"):
    from intelligent_invoice_platform.gateway.providers import litellm_provider


@pytest.fixture
def completion(monkeypatch):
    mock = AsyncMock()
    monkeypatch.setattr(litellm_provider, "acompletion", mock)
    return mock


@pytest.mark.parametrize("schema", [None, {"type": "object"}])
def test_plain_text(completion, schema):
    request = LLMRequest(
        model="test",
        response_schema=schema,
        messages=[Message(role="user", content="  hello\n")],
    )
    assert request.tools is None and request.messages[0].tool_calls == []
    message = SimpleNamespace(content="answer", tool_calls=None)
    completion.return_value = SimpleNamespace(
        model="test", choices=[SimpleNamespace(message=message, finish_reason="stop")]
    )
    result = asyncio.run(litellm_provider.LiteLLMProvider().generate(request))
    assert result.content == "answer" and result.tool_calls == []
    fmt = completion.await_args.kwargs["response_format"]
    if schema is None:
        assert fmt is None
    else:
        assert fmt["json_schema"]["schema"] == schema
        assert fmt["json_schema"]["strict"] is True
    assert completion.await_args.kwargs["messages"] == [
        {"role": "user", "content": "  hello\n"}
    ]


@pytest.mark.parametrize(
    "options,reason",
    [
        ({"tools": INVOICE_TOOLS}, "Tool calling"),
        ({"generation_config": GenerationConfig(top_k=2)}, "top_k"),
        (
            {
                "messages": [
                    Message(role="tool", tool_name="lookup_supplier", content="{}")
                ]
            },
            "history",
        ),
        (
            {
                "messages": [
                    Message(
                        role="assistant",
                        content="",
                        tool_calls=[ToolCall(name="lookup_supplier", arguments={})],
                    )
                ]
            },
            "history",
        ),
    ],
)
def test_unsupported_features(completion, options, reason):
    request = LLMRequest.model_validate(
        {
            "model": "test",
            "messages": [Message(role="user", content="hello")],
            **options,
        }
    )
    with pytest.raises(ProviderError, match=reason):
        asyncio.run(litellm_provider.LiteLLMProvider().generate(request))
    completion.assert_not_awaited()


def test_blank_supplier_rejected():
    with pytest.raises(ValidationError):
        LookupSupplierArguments(supplier_name="   ")
