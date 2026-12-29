import asyncio
from pathlib import Path

from intelligent_invoice_platform.gateway.providers.litellm_provider import (
    LiteLLMProvider,
)
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_service import process_invoice


async def main() -> None:

    provider = LiteLLMProvider(
        api_base="http://localhost:11434",
    )

    gateway = LLMGateway(provider)

    result = await process_invoice(
        file_path=Path(
            "tests/fixtures/invoices/TC-001.pdf"
        ),
        gateway=gateway,
        model="ollama_chat/qwen2.5:3b",
    )

    print(result.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())