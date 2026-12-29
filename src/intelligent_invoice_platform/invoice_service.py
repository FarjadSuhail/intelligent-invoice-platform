import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Protocol

from intelligent_invoice_platform.document_ingestion import (
    extract_pdf_text,
)
from intelligent_invoice_platform.gateway.schemas import (
    GenerationConfig,
    LLMRequest,
    LLMResponse,
)
from intelligent_invoice_platform.invoice_prompts import (
    SYSTEM_PROMPT_V1,
    build_invoice_messages,
)
from intelligent_invoice_platform.invoice_schemas import (
    InvoiceExtraction,
)
from intelligent_invoice_platform.invoice_validation import (
    validate_invoice,
)
from intelligent_invoice_platform.processing_schemas import (
    InvoiceProcessingResult,
)


class InvoiceGateway(Protocol):
    async def generate(self, request: LLMRequest) -> LLMResponse: ...


# Serialize PyMuPDF access while allowing concurrent async model calls.
_pdf_worker = ThreadPoolExecutor(max_workers=1)


async def extract_invoice_from_pdf(
    file_path: Path,
    gateway: InvoiceGateway,
    model: str,
) -> InvoiceExtraction:
    """Extract structured invoice information from a PDF."""

    text = await asyncio.get_running_loop().run_in_executor(
        _pdf_worker, extract_pdf_text, file_path
    )

    messages = build_invoice_messages(text, SYSTEM_PROMPT_V1)

    response_schema = InvoiceExtraction.model_json_schema()

    request = LLMRequest(
        model=model,
        messages=messages,
        generation_config=GenerationConfig(
            temperature=0.0,
            max_output_tokens=500,
        ),
        response_schema=response_schema,
    )

    response = await gateway.generate(request)

    return InvoiceExtraction.model_validate_json(response.content)


async def process_invoice(
    file_path: Path,
    gateway: InvoiceGateway,
    model: str,
) -> InvoiceProcessingResult:
    """Extract and validate an invoice from a PDF."""
    invoice = await extract_invoice_from_pdf(
        file_path=file_path,
        gateway=gateway,
        model=model,
    )
    validation = validate_invoice(invoice)

    return InvoiceProcessingResult(
        invoice=invoice,
        validation=validation,
    )
