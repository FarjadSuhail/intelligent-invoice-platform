
import asyncio
from pathlib import Path

from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_service import process_invoice


async def main() -> None:
    gateway = LLMGateway(OllamaProvider())

    result = await process_invoice(
        file_path=Path("tests/fixtures/invoices/TC-001.pdf"),
        gateway=gateway,
        model="qwen2.5:3b",
    )

    print(result.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())
