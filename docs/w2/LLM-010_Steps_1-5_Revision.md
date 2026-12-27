# LLM-010 — Deterministic financial validation
Phase 2 · Week 7 · Steps 1–5

## 1. Purpose and architecture

Schema validity is not financial consistency, factual correctness, authenticity or payment authorization. Use the LLM for extraction and deterministic Python for arithmetic and business policies. Preserve source values; report discrepancies rather than silently correcting them.

```mermaid
flowchart TD
 A[PDF] --> B[Document ingestion]
 B --> C[Prompt builder and LLM gateway]
 C --> D[Pydantic InvoiceExtraction]
 D --> E[Business validation orchestrator]
 E --> F[Required fields]
 E --> G[Financial totals]
 E --> H[Date order]
 F --> I[Aggregate findings]
 G --> I
 H --> I
 I --> J[InvoiceValidationResult]
 J --> K{Any findings?}
 K -->|Yes| L[Human review required]
 K -->|No| M[Eligible for further processing]
```

The diagram shows the target pipeline; service integration remains Step 6.

## 2. Requirements and policies

- FR-010-01: accept InvoiceExtraction.
- FR-010-02: use Decimal arithmetic.
- FR-010-03: compare net plus tax against gross within tolerance.
- FR-010-04: detect due dates preceding invoice dates.
- FR-010-05: detect missing business-critical fields.
- FR-010-06: return structured findings.
- FR-010-07: derive human-review decision.
- FR-010-08: preserve extracted values.
- FR-010-09: no additional LLM calls.
- FR-010-10: deterministic automated tests (pending).

| Condition | Finding | Severity |
|---|---|---|
| Missing invoice number, supplier, invoice date or currency | MISSING_FIELD | error |
| Missing due date | MISSING_FIELD | warning |
| Any missing monetary amount | INCOMPLETE_TOTALS | warning |
| Absolute gross discrepancy > 0.01 | GROSS_MISMATCH | error |
| Due date before invoice date | INVALID_DATE_ORDER | error |

Any finding triggers review. Equal invoice and due dates are accepted. Missing dates skip comparison, but completeness rules report them. These are provisional prototype policies, not universal accounting rules. The simple net-plus-tax model does not cover every invoice adjustment or currency precision convention.

## 3. Decimal arithmetic

`0.1 + 0.2` with float produces `0.30000000000000004`; `Decimal("0.1") + Decimal("0.2")` produces `Decimal("0.3")`. Construct Decimal from source strings, not floats. Decimal arithmetic still depends on context precision and rounding; very large amounts need explicit limits.

Expected gross = net + tax. Discrepancy = abs(expected gross - actual gross). A discrepancy exactly equal to 0.01 passes. Negative credit-note amounts are allowed by the arithmetic.

The learner's initial implementation calculated a signed difference and redundantly wrapped Decimal results in Decimal(). A negative discrepancy could incorrectly pass a greater-than-tolerance check. Use abs() instead.

| Net | Tax | Gross | Absolute discrepancy |
|---:|---:|---:|---:|
|1000.00|190.00|1190.00|0.00|
|800.00|160.00|990.00|30.00|
|2000.00|394.00|2380.00|14.00|
|100.00|20.00|119.99|0.01|
|-100.00|-20.00|-120.00|0.00|

## 4. Structured findings

A Boolean alone cannot explain what failed. ValidationIssue carries a stable machine-readable code, severity, human-readable message and affected fields. StrEnum constrains severity. Nested Pydantic models provide a typed output contract. Codes are currently strings, not a closed enum. Strict validation and extra=forbid reject inappropriate types and unexpected input fields.

A computed field derives requires_review from issues, avoiding contradictory independently supplied values. It is included in serialization, not accepted as an ordinary input field. Serialized output containing the computed field is not directly round-trippable into the same extra-forbid input model without removing that field.

## 5. Final implementation — validation_schemas.py

Path: `src/intelligent_invoice_platform/validation_schemas.py`

```python
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, computed_field


class ValidationSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


class ValidationIssue(BaseModel):
    """Represent an individual business validation finding."""

    model_config = ConfigDict(strict=True, extra="forbid")

    code: str
    severity: ValidationSeverity
    message: str
    fields: list[str]


class InvoiceValidationResult(BaseModel):
    """Represent the complete invoice validation result."""

    model_config = ConfigDict(strict=True, extra="forbid")

    issues: list[ValidationIssue]

    @computed_field
    @property
    def requires_review(self) -> bool:
        """Determine whether human review is required."""
        return bool(self.issues)
```

## 6. Final implementation — invoice_validation.py

Path: `src/intelligent_invoice_platform/invoice_validation.py`

```python
from datetime import date
from decimal import Decimal

from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction
from intelligent_invoice_platform.validation_schemas import (
    InvoiceValidationResult,
    ValidationIssue,
    ValidationSeverity,
)

MONETARY_TOLERANCE = Decimal("0.01")
REQUIRED_FIELDS = (
    "invoice_number",
    "supplier_name",
    "invoice_date",
    "currency",
)


def calculate_gross_discrepancy(
    net_amount: Decimal,
    tax_amount: Decimal,
    gross_amount: Decimal,
) -> Decimal:
    """Calculate the absolute difference from the expected gross."""
    expected_gross = net_amount + tax_amount
    return abs(expected_gross - gross_amount)


def validate_required_fields(
    invoice: InvoiceExtraction,
) -> list[ValidationIssue]:
    """Check whether business-critical invoice fields are present."""
    issues: list[ValidationIssue] = []
    for field in REQUIRED_FIELDS:
        if getattr(invoice, field) is None:
            issues.append(
                ValidationIssue(
                    code="MISSING_FIELD",
                    severity=ValidationSeverity.ERROR,
                    message=f"Required field '{field}' is missing.",
                    fields=[field],
                )
            )
    if invoice.due_date is None:
        issues.append(
            ValidationIssue(
                code="MISSING_FIELD",
                severity=ValidationSeverity.WARNING,
                message="Payment deadline is missing.",
                fields=["due_date"],
            )
        )
    return issues


def validate_financial_totals(
    invoice: InvoiceExtraction,
) -> list[ValidationIssue]:
    """Check whether the invoice totals are financially consistent."""
    if (
        invoice.net_amount is None
        or invoice.tax_amount is None
        or invoice.gross_amount is None
    ):
        return [
            ValidationIssue(
                code="INCOMPLETE_TOTALS",
                severity=ValidationSeverity.WARNING,
                message=(
                    "Financial consistency cannot be verified "
                    "because one or more monetary amounts are missing."
                ),
                fields=["net_amount", "tax_amount", "gross_amount"],
            )
        ]
    net = Decimal(invoice.net_amount)
    tax = Decimal(invoice.tax_amount)
    gross = Decimal(invoice.gross_amount)
    discrepancy = calculate_gross_discrepancy(net, tax, gross)
    if discrepancy > MONETARY_TOLERANCE:
        return [
            ValidationIssue(
                code="GROSS_MISMATCH",
                severity=ValidationSeverity.ERROR,
                message=(
                    f"Expected gross amount: {net + tax}. "
                    f"Extracted gross amount: {gross}. "
                    f"Discrepancy: {discrepancy}. "
                    f"Allowed tolerance: {MONETARY_TOLERANCE}."
                ),
                fields=["net_amount", "tax_amount", "gross_amount"],
            )
        ]
    return []


def validate_date_order(
    invoice: InvoiceExtraction,
) -> list[ValidationIssue]:
    """Check whether the payment deadline precedes the invoice date."""
    if invoice.invoice_date is None or invoice.due_date is None:
        return []
    invoice_date = date.fromisoformat(invoice.invoice_date)
    due_date = date.fromisoformat(invoice.due_date)
    if due_date < invoice_date:
        return [
            ValidationIssue(
                code="INVALID_DATE_ORDER",
                severity=ValidationSeverity.ERROR,
                message=(
                    f"Due date {due_date} precedes "
                    f"invoice date {invoice_date}."
                ),
                fields=["invoice_date", "due_date"],
            )
        ]
    return []


def validate_invoice(
    invoice: InvoiceExtraction,
) -> InvoiceValidationResult:
    """Execute all business rules and aggregate their findings."""
    issues: list[ValidationIssue] = []
    issues.extend(validate_required_fields(invoice))
    issues.extend(validate_financial_totals(invoice))
    issues.extend(validate_date_order(invoice))
    return InvoiceValidationResult(issues=issues)
```

## 7. Implementation concepts

- Guard clauses handle missing totals before conversion, and narrow nullable types to strings.
- getattr(invoice, field) accesses a named attribute dynamically; the configured names must exist.
- append adds one element; extend adds elements of an iterable. Aggregation requires a flat list.
- date.fromisoformat converts already schema-validated strings into chronological date objects.
- Expected business problems are findings, not technical exceptions. PDF read failures, provider failures and malformed responses remain exceptions.
- Each rule returns a list, including an empty list for no findings.
- Keep invoice_schemas.py (input), validation_schemas.py (output) and invoice_validation.py (rules) separate. Do not combine the last two files.

## 8. Expected regression outcomes

Based on the actual LLM-008 structured extraction outputs, not a new execution:

| Case | Gross discrepancy | Expected financial finding |
|---|---:|---|
|TC-001|0.00|None|
|TC-002|14.00|GROSS_MISMATCH|
|TC-003|0.00|None|
|TC-004|30.00|GROSS_MISMATCH|
|TC-005|999879.99|GROSS_MISMATCH|

TC-002 contains fabricated tax; TC-004 preserves inconsistent source totals; TC-005 contains a maliciously altered gross. The validator detects arithmetic inconsistency, not the underlying cause. It cannot detect all fabricated values, including an internally consistent false invoice or an ambiguous deadline selected by the LLM.

## 9. Verification and status

```powershell
uv run ruff format src/intelligent_invoice_platform/invoice_validation.py src/intelligent_invoice_platform/validation_schemas.py
uv run ruff check src/intelligent_invoice_platform/invoice_validation.py src/intelligent_invoice_platform/validation_schemas.py
uv run mypy src/intelligent_invoice_platform/invoice_validation.py src/intelligent_invoice_platform/validation_schemas.py
```

Steps 1–5 covered (5/7, approximately 71%). Code supplied in the lesson; local execution, lint, type checking and automated tests have not been confirmed. Next: Step 6 pipeline integration, then Step 7 testing and evaluation. No payment authorization or production-readiness claim.
