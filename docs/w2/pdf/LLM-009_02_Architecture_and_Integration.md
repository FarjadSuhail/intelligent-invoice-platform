# LLM-009 — Architecture and end-to-end integration

Week 7 · Intelligent Invoice Platform · Revision 2 of 3

## 5.1 Architecture diagram

The document ingestion, prompt builder, schema generator and gateway are reusable components. The schema and messages are separate inputs to the request, rather than one transforming into the other.

```mermaid
flowchart TD
 A[TC-001.pdf] --> B[LLM-009: extract_pdf_text]
 B --> C[Raw invoice text]
 C --> D[LLM-007: build_invoice_messages with V1]
 D --> E[System and user messages]
 F[LLM-008: InvoiceExtraction.model_json_schema] --> G[LLMRequest]
 E --> G
 H[Model and GenerationConfig] --> G
 G --> I[LLM-006: LLMGateway]
 I --> J[OllamaProvider: qwen2.5:3b]
 J --> K[Schema-constrained JSON response]
 K --> L[InvoiceExtraction.model_validate_json]
 L --> M[Typed InvoiceExtraction object]
 M -. Upcoming LLM-010 .-> N[Financial business validation and review]
```

Plain-text fallback: PDF → ingestion → source text → prompt builder → messages + JSON Schema + generation configuration → gateway → Ollama → raw JSON → independent Pydantic validation → typed invoice → future business validation.

## 5.4 Processing workflow (BPM-style)

```mermaid
flowchart TD
 A([Start: receive Path]) --> B[Validate filesystem properties]
 B --> C{Valid file?}
 C -- No --> X[Raise application error]
 C -- Yes --> D[Open PDF once using context manager]
 D --> E[Validate opened document]
 E --> F{Valid document?}
 F -- No --> X
 F -- Yes --> G[Extract next page with sort=True]
 G --> H{Enough text?}
 H -- No --> Y[Raise InsufficientTextError]
 H -- Yes --> I[Append page marker and text]
 I --> J{More pages?}
 J -- Yes --> G
 J -- No --> K[Close PDF and join text]
 K --> L[Build messages and JSON Schema]
 L --> M[Await gateway generation]
 M --> N[Validate response with Pydantic]
 N --> O{Valid response?}
 O -- No --> Z[Propagate ValidationError]
 O -- Yes --> P([Return InvoiceExtraction])
```

Context manager closes the document on failures inside the open scope as well. Gateway errors propagate; anticipated PDF parser/I/O errors are translated. The workflow is illustrative, not an executable BPMN specification.

## Validation and resource-management diagram

```mermaid
flowchart TD
 A[extract_pdf_text] --> B[validate_pdf_file: path, suffix, size]
 B --> C
 subgraph OpenOnce[Context manager: document open once]
 C[validate_pdf_document: format, password, pages] --> D[Extract page text]
 D --> E[validate_page_text: minimum length]
 E --> F[Accumulate formatted page]
 F --> G{More pages?}
 G -- Yes --> D
 end
 G -- No --> H[Close document]
 H --> I[Join and return strings]
```

## Exception translation diagram

```mermaid
flowchart TD
 A[extract_pdf_text] --> B{Failure category}
 B --> C[Application validation error]
 B --> D[FileDataError or OSError]
 B --> E[Unexpected error]
 C --> F[Propagate unchanged]
 D --> G[Raise DocumentReadError from original cause]
 E --> H[Propagate for debugging]
 F --> I[Caller]
 G --> I
 H --> I
```

## Composition, orchestration and dependency injection

Composition combines independent components. Orchestration coordinates their execution and data flow. The learner proposed moving checks out of the core extraction function; the resulting design separates filesystem, opened-document and extracted-text validation without opening twice. This is separation of concerns and focused responsibility, not a requirement to create a class for every operation.

| Component | Input | Output |
|---|---|---|
| Ingestion | Path | str |
| Prompt builder | text and V1 prompt | list of Message |
| Schema generator | InvoiceExtraction class | JSON Schema dict |
| Gateway | LLMRequest | LLMResponse |
| Pydantic | response content | InvoiceExtraction |

Pass the gateway into the service rather than constructing OllamaProvider inside it. This enables provider substitution, mock testing and client reuse. Provider-specific configuration stays at the composition boundary. The gateway still needs a provider supporting structured output; multi-provider capability enforcement is future work.

## Complete service implementation

`src/intelligent_invoice_platform/invoice_service.py`

```python
from pathlib import Path
from intelligent_invoice_platform.document_ingestion import extract_pdf_text
from intelligent_invoice_platform.gateway.schemas import GenerationConfig, LLMRequest
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_prompts import SYSTEM_PROMPT_V1, build_invoice_messages
from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction


async def extract_invoice_from_pdf(
    file_path: Path,
    gateway: LLMGateway,
    model: str,
) -> InvoiceExtraction:
    """Extract structured invoice information from a PDF."""
    text = extract_pdf_text(file_path)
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
```

Pydantic BaseModel construction uses keyword arguments. The learner's initial positional call also referenced an undefined generation_config; both were corrected. V1, temperature 0 and max 500 output tokens preserve the earlier baseline settings. Temperature zero does not guarantee reproducibility. Ollama adapter forwards `response_schema` as SDK `format=request.response_schema`. Independent validation remains necessary.

## End-to-end experiment

`experiments/pdf_experiment.py`

```python
import asyncio
from pathlib import Path
from intelligent_invoice_platform.gateway.providers.ollama_provider import OllamaProvider
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_service import extract_invoice_from_pdf


async def main() -> None:
    gateway = LLMGateway(OllamaProvider())
    invoice = await extract_invoice_from_pdf(
        file_path=Path("tests/fixtures/invoices/TC-001.pdf"),
        gateway=gateway,
        model="qwen2.5:3b",
    )
    print(invoice.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())
```

Run `uv run python -m experiments.pdf_experiment` from repository root.

## Final five-stage pipeline diagram

```mermaid
flowchart TD
 A[PDF file: unstructured document] --> B[Document ingestion: validated source text]
 B --> C[Prompt builder: LLM messages]
 C --> D[LLM gateway: schema-constrained generation]
 D --> E[Pydantic validation: typed invoice object]
```

## Boundaries and future improvements

The synchronous PDF extraction runs inside an async function. Acceptable for sequential local experiments, but may block an API event loop; consider bounded worker-thread or process offloading later. The service returns only the invoice, not latency/token metadata. No retries, automatic context budgeting, OCR, financial correction or source verification are added here. Schema validity does not prove factual correctness or authorization. Treat PDF content as untrusted; prompt injection remains possible. Future FastAPI uploads require controlled storage, size limits, isolation, authentication and resource/time limits. Do not accept arbitrary server filesystem paths from remote clients.
