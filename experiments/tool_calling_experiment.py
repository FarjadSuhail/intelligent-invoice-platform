"""Run synthetic native tool requests without dispatching any functions."""

import asyncio
import json
from typing import Any
from unittest.mock import patch

from ollama import ChatResponse
from pydantic import ValidationError

from intelligent_invoice_platform.gateway.exceptions import ProviderError
from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.schemas import LLMRequest, Message, ToolCall
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.tools.definitions import INVOICE_TOOLS
from intelligent_invoice_platform.tools.schemas import (
    CheckDuplicateInvoiceArguments,
    LookupPurchaseOrderArguments,
    LookupSupplierArguments,
)

MODEL = "qwen2.5:3b"
CASES = {
    "lookup_supplier": "Check whether Muster GmbH is a registered supplier.",
    "check_duplicate_invoice": "Check whether invoice INV-123 for supplier ID SUP-007 is a duplicate.",
    "lookup_purchase_order": "Retrieve the details of purchase order PO-456.",
}


def validate_arguments(call: ToolCall) -> str:
    try:
        match call.name:
            case "lookup_supplier":
                LookupSupplierArguments.model_validate(call.arguments)
            case "check_duplicate_invoice":
                CheckDuplicateInvoiceArguments.model_validate(call.arguments)
            case "lookup_purchase_order":
                LookupPurchaseOrderArguments.model_validate(call.arguments)
            case _:
                return "unknown tool"
    except ValidationError as exc:
        return str(exc)
    return "valid"


async def main() -> None:
    provider = OllamaProvider()
    gateway = LLMGateway(provider)
    chat = provider._client.chat

    async def record_chat(**kwargs: Any) -> ChatResponse:
        # Forward the real request and capture the SDK response before normalization.
        native = await chat(**kwargs)
        assert isinstance(native, ChatResponse)
        print(native.model_dump_json(exclude_none=True))
        return native

    with patch.object(provider._client, "chat", new=record_chat):
        for target, question in CASES.items():
            print(target, MODEL, provider.name)
            request = LLMRequest(
                model=MODEL,
                messages=[
                    Message(
                        role="user",
                        content=question
                        + " Use the appropriate available tool. Do not invent information.",
                    )
                ],
                tools=INVOICE_TOOLS,
            )
            try:
                response = await gateway.generate(request)
            except ProviderError as exc:
                print(type(exc).__name__, exc, exc.__cause__)
                continue
            print(response.model_dump_json())
            print(
                json.dumps(
                    {
                        "count": len(response.tool_calls),
                        "selection_correct": [c.name for c in response.tool_calls]
                        == [target],
                        "validation": [
                            validate_arguments(c) for c in response.tool_calls
                        ],
                    }
                )
            )


if __name__ == "__main__":
    asyncio.run(main())
