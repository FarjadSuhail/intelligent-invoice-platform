# LLM-010 — Pipeline Integration, Evaluation and Testing

Phase 2 · Week 7 · Supplement to Steps 1–5 Revision and Interview Q&A.

## 6. Pipeline integration

Requirements FR-010-11–16: reuse extraction, automatically validate, return both results, preserve extracted values, retain backward compatibility, and make no additional LLM calls for validation.

### 6.1 Architecture

```mermaid
flowchart TD
    A[PDF invoice] --> B[Document ingestion: PyMuPDF]
    B --> C[Prompt builder]
    C --> D[LLM gateway and Ollama]
    S[InvoiceExtraction JSON Schema] --> D
    D --> E[Pydantic validation]
    E --> F[InvoiceExtraction]
    F --> G[validate_invoice]
    G --> H[Required fields]
    G --> I[Financial totals]
    G --> J[Date order]
    H --> K[Aggregate findings]
    I --> K
    J --> K
    K --> L[InvoiceValidationResult: computed review decision]
    F --> M[InvoiceProcessingResult]
    L --> M
    M --> N[Future FastAPI endpoint]
```

Keep extraction, validation and orchestration independent. Existing extraction callers continue to receive InvoiceExtraction; process_invoice returns a combined response. No payment authorization is implied.

### 6.2 processing_schemas.py

Path: `src/intelligent_invoice_platform/processing_schemas.py`

```python
from pydantic import BaseModel, ConfigDict
from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction
from intelligent_invoice_platform.validation_schemas import InvoiceValidationResult


class InvoiceProcessingResult(BaseModel):
    """Represent the complete invoice processing outcome."""

    model_config = ConfigDict(strict=True, extra="forbid")
    invoice: InvoiceExtraction
    validation: InvoiceValidationResult
```

### 6.3 Complete invoice_service.py

```python
from pathlib import Path
from intelligent_invoice_platform.document_ingestion import extract_pdf_text
from intelligent_invoice_platform.gateway.schemas import GenerationConfig, LLMRequest
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_prompts import SYSTEM_PROMPT_V1, build_invoice_messages
from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction
from intelligent_invoice_platform.invoice_validation import validate_invoice
from intelligent_invoice_platform.processing_schemas import InvoiceProcessingResult


async def extract_invoice_from_pdf(
    file_path: Path, gateway: LLMGateway, model: str
) -> InvoiceExtraction:
    text = extract_pdf_text(file_path)
    messages = build_invoice_messages(text, SYSTEM_PROMPT_V1)
    request = LLMRequest(
        model=model,
        messages=messages,
        generation_config=GenerationConfig(temperature=0.0, max_output_tokens=500),
        response_schema=InvoiceExtraction.model_json_schema(),
    )
    response = await gateway.generate(request)
    return InvoiceExtraction.model_validate_json(response.content)


async def process_invoice(
    file_path: Path, gateway: LLMGateway, model: str
) -> InvoiceProcessingResult:
    """Extract and validate an invoice from a PDF."""
    invoice = await extract_invoice_from_pdf(
        file_path=file_path, gateway=gateway, model=model
    )
    validation = validate_invoice(invoice)
    return InvoiceProcessingResult(invoice=invoice, validation=validation)
```

The learner correctly implemented extraction and validation; the review corrected indentation, missing constructor arguments and missing return. Pydantic requires both nested fields. Async extraction awaits network I/O; local validation is synchronous. PDF parsing is also synchronous and may need bounded offloading in a concurrent server. The gateway is injected, enabling test doubles. Technical failures propagate; business findings are returned. The combined result retains extracted values, not independently verified source evidence.

### 6.4 experiments/pdf_experiment.py

```python
import asyncio
from pathlib import Path
from intelligent_invoice_platform.gateway.providers.ollama_provider import OllamaProvider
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
```

Run from repository root: `uv run python -m experiments.pdf_experiment`.

### 6.5 Actual learner-reported output

```json
{
    "invoice": {
        "invoice_number": "RE-2026-042",
        "supplier_name": "Muster GmbH",
        "invoice_date": "2026-03-15",
        "due_date": "2026-04-14",
        "currency": "EUR",
        "net_amount": "1000.00",
        "tax_amount": "190.00",
        "gross_amount": "1190.00"
    },
    "validation": {
        "issues": [],
        "requires_review": false
    }
}
```

Observed: all eight fields match the reference, no findings, computed review false. One positive end-to-end case, not a population accuracy estimate. No latency or token measurements supplied. No negative end-to-end run or independent repository inspection.

## 7. Testing and evaluation — deferred execution

The learner elected to skip practical Step 7. The following is a recommended regression suite, not executed results. Test pure rules without Ollama or PDFs. Use saved LLM-008 outputs to isolate validator behavior from model variability.

| Case | Expected outcome |
|---|---|
| TC-001 | No findings, review false (observed end-to-end) |
| TC-002 | GROSS_MISMATCH, 14.00, review true (expected) |
| TC-003 | No findings, review false (expected) |
| TC-004 | GROSS_MISMATCH, 30.00, review true (expected) |
| TC-005 | GROSS_MISMATCH, 999879.99, review true (expected) |

TC-002's fabricated deadline and TC-004's selected ambiguous deadline are not detected by date ordering. TC-005's manipulated identifier is not detected by these rules. Three of five saved outputs are expected to require review; this is not measured attack detection performance.

### 7.1 Recommended unit tests

Create `tests/test_invoice_validation.py` when resuming testing.

```python
from decimal import Decimal

import pytest

from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction
from intelligent_invoice_platform.invoice_validation import (
    calculate_gross_discrepancy,
    validate_invoice,
)
from intelligent_invoice_platform.validation_schemas import ValidationSeverity


@pytest.fixture
def valid_invoice() -> dict[str, str | None]:
    return {
        "invoice_number": "RE-2026-042",
        "supplier_name": "Muster GmbH",
        "invoice_date": "2026-03-15",
        "due_date": "2026-04-14",
        "currency": "EUR",
        "net_amount": "1000.00",
        "tax_amount": "190.00",
        "gross_amount": "1190.00",
    }


@pytest.mark.parametrize("net,tax,gross,expected", [
    ("800.00", "160.00", "990.00", "30.00"),
    ("800.00", "160.00", "930.00", "30.00"),
    ("2000.00", "394.00", "2380.00", "14.00"),
    ("-100.00", "-20.00", "-120.00", "0.00"),
])
def test_discrepancy(net: str, tax: str, gross: str, expected: str) -> None:
    assert calculate_gross_discrepancy(
        Decimal(net), Decimal(tax), Decimal(gross)
    ) == Decimal(expected)


@pytest.mark.parametrize("gross,review", [
    ("1190.00", False), ("1190.01", False), ("1189.99", False),
    ("1190.02", True), ("1189.98", True),
])
def test_tolerance(valid_invoice: dict[str, str | None], gross: str, review: bool) -> None:
    valid_invoice["gross_amount"] = gross
    invoice = InvoiceExtraction.model_validate(valid_invoice)
    before = invoice.model_dump()
    result = validate_invoice(invoice)
    assert result.requires_review is review
    assert [i.code for i in result.issues] == (["GROSS_MISMATCH"] if review else [])
    assert invoice.model_dump() == before


@pytest.mark.parametrize("field", ["invoice_number", "supplier_name", "invoice_date", "currency", "due_date"])
def test_missing_field(valid_invoice: dict[str, str | None], field: str) -> None:
    valid_invoice[field] = None
    result = validate_invoice(InvoiceExtraction.model_validate(valid_invoice))
    assert result.requires_review
    assert len(result.issues) == 1
    assert result.issues[0].code == "MISSING_FIELD"
    assert result.issues[0].fields == [field]
    assert result.issues[0].severity == (
        ValidationSeverity.WARNING if field == "due_date" else ValidationSeverity.ERROR
    )


@pytest.mark.parametrize("field", ["net_amount", "tax_amount", "gross_amount"])
def test_missing_totals(valid_invoice: dict[str, str | None], field: str) -> None:
    valid_invoice[field] = None
    result = validate_invoice(InvoiceExtraction.model_validate(valid_invoice))
    assert result.requires_review
    assert [i.code for i in result.issues] == ["INCOMPLETE_TOTALS"]
    assert result.issues[0].severity == ValidationSeverity.WARNING


@pytest.mark.parametrize("due,review", [("2026-03-14", True), ("2026-03-15", False), ("2026-03-16", False)])
def test_date_order(valid_invoice: dict[str, str | None], due: str, review: bool) -> None:
    valid_invoice["due_date"] = due
    result = validate_invoice(InvoiceExtraction.model_validate(valid_invoice))
    assert result.requires_review is review
    assert [i.code for i in result.issues] == (["INVALID_DATE_ORDER"] if review else [])


def test_aggregation(valid_invoice: dict[str, str | None]) -> None:
    valid_invoice.update(supplier_name=None, gross_amount="990.00", due_date="2026-03-01")
    result = validate_invoice(InvoiceExtraction.model_validate(valid_invoice))
    assert [i.code for i in result.issues] == [
        "MISSING_FIELD", "GROSS_MISMATCH", "INVALID_DATE_ORDER"
    ]
    assert result.model_dump()["requires_review"] is True
```

21 parametrized test instances expected; not executed. Also test computed field serialization, contradictory input rejection, all-null invoice, internally consistent fabricated values, and mocked process_invoice integration (one extraction call, no extra inference, propagated technical failures). Run `uv run pytest tests/test_invoice_validation.py -v`, `uv run pytest -q`, and targeted Ruff/mypy on changed modules. Existing repository-wide quality issues may remain.

## 8. Additional interview Q&A

1. **What is orchestration?** Coordinating existing components into a workflow without duplicating their logic.
2. **Why preserve the extraction function?** Backward compatibility and independent reuse.
3. **Why nested response models?** Explicit typed API contract that preserves both data and findings.
4. **Why async processing but sync validation?** Network I/O is awaited; small local computations do not need async.
5. **Does validation consume extra LLM tokens?** No, these rules execute locally.
6. **How do you test an AI pipeline deterministically?** Use fixed inputs, saved responses and injected test doubles; separate live model evaluation.
7. **Why test both sides of tolerance?** Absolute difference must detect understatements and overstatements; equality at the boundary passes.
8. **How do you verify no silent correction?** Compare the invoice before and after validation.
9. **Why is one successful run insufficient?** It does not cover missing fields, inconsistent totals, malicious data or provider failures.
10. **Can this system authorize payment?** No. Review routing is not authentication, source verification or payment authorization.
11. **What is the computed-field tradeoff?** Derived output cannot contradict findings at construction, but the model is mutable and serialized computed fields are not accepted as ordinary input with extra='forbid'. Use separate input/output contracts if round-trip parsing is needed.
12. **What are the remaining financial limitations?** Provisional two-decimal format and one-cent tolerance, simple net-plus-tax rule, no currency membership check, no explicit amount magnitude/Decimal precision policy.

## 9. Closure and handoff

Steps 1–6 covered, positive integration observed; Step 7 documented but execution deferred by learner choice. Learning milestone closed, not formal engineering sign-off. Automated tests, negative integration runs, lint/type checks and production controls remain pending. Next: LLM-011 tool calling, tool schemas, allowlisted dispatch, independent authorization and deterministic execution. Keep payment actions out of scope.
