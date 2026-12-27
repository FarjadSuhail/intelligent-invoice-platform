import asyncio
from pathlib import Path

from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_service import (
    extract_invoice_from_pdf,
)


async def main() -> None:
    gateway = LLMGateway(OllamaProvider())

    file_path = Path("tests/fixtures/invoices/TC-001.pdf")

    invoice = await extract_invoice_from_pdf(
        file_path=file_path,
        gateway=gateway,
        model="qwen2.5:3b",
    )

    print(invoice.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())