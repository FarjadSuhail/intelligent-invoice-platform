# LLM-008 — Structured Outputs and Validation

Phase 2 · Week 7 · Revision checkpoint: Steps 1–4.5

## 1. Objective and architecture

LLM-007 demonstrated that valid JSON can contain invented values, incorrect formats and unauthorized fields. LLM-008 introduces a machine-readable output contract.

Invoice document (untrusted) → prompt builder → gateway/provider with JSON Schema → raw response → independent Pydantic validation → typed extraction → deterministic financial validation (LLM-010).

- Prompt-based JSON: instructions only; compliance is not guaranteed.
- JSON mode: provider-supported JSON formatting, not necessarily a particular schema.
- Schema-constrained generation: restricts token choices according to a supported grammar/schema. Invalid choices are masked; remaining probabilities may be renormalized. Provider support varies.
- Application validation: independently accepts or rejects the received response. Neither constrained generation nor validation guarantees factual correctness or authorization.

## 2. Required, nullable and strict fields

| Pydantic v2 declaration | Missing key | Explicit null |
|---|---|---|
| `value: str` | Reject | Reject |
| `value: str \| None` | Reject | Accept |
| `value: str \| None = None` | Accept | Accept |

Our eight fields are required but nullable. Explicit null means unavailable or ambiguous information; a missing key violates the contract.

`ConfigDict(strict=True, extra="forbid")` enforces strict types and rejects unexpected fields. Strict typing does not validate the meaning or format of strings.

Extra-field policies: `ignore` (default, discards), `allow` (retains), `forbid` (raises validation error). Rejecting an injected `approved: true` field is useful, but a fabricated invoice number or amount may still pass.

## 3. Field validators

`@field_validator` can apply one function to multiple fields. Use `@classmethod`, accept `None`, raise `ValueError` for invalid input, and return the original valid value. Pydantic collects validation failures into `ValidationError`.

- Nonblank identifiers and supplier names: `if not value.strip()` rejects empty/whitespace-only strings without altering valid source text.
- Dates: `date.fromisoformat(value)` checks calendar validity; comparing `parsed_date.isoformat()` with the original enforces canonical YYYY-MM-DD. Python 3.12 accepts some other ISO representations, such as `20260315`.
- Round-trip validation: parse, serialize canonically, compare with original.
- Exception chaining: `raise ValueError("Invalid date") from exc` retains the original cause.
- Currency: exactly three uppercase ASCII letters; this is format validation, not ISO 4217 registry membership.
- Amounts: optional minus, ASCII digits, decimal point, exactly two fractional digits. Negative values are allowed at extraction level for credits/adjustments; business rules come later.

## 4. Decimal and monetary representation

```python
from decimal import Decimal

0.1 + 0.2                          # 0.30000000000000004
Decimal("0.1") + Decimal("0.2")    # Decimal('0.3')
Decimal(0.1)                       # preserves the binary float approximation
```

Binary floats cannot represent many decimal fractions exactly. Construct Decimal from strings to preserve decimal representation. Decimal arithmetic still requires suitable precision and rounding policies.

Architectural decision: keep amounts as strings at the LLM-facing boundary; validate without repairing; convert validated amounts to Decimal for internal financial calculations. Net + tax = gross is a separate business check. Two fractional digits are our current invoice contract, not a universal rule for every currency.

## 5. Regex reference

| Pattern | Meaning |
|---|---|
| `[A-Z]{3}` | Exactly three uppercase ASCII letters |
| `-?[0-9]+\.[0-9]{2}` | Monetary string |
| `[0-9]{4}-[0-9]{2}-[0-9]{2}` | Date shape |
| `^` and `$` | Start/end anchors |
| `?`, `+`, `{n}` | Optional, one or more, exactly n repetitions |
| `\.` | Literal decimal point |

`re.fullmatch()` checks the entire string. Pydantic Field patterns are not implicitly full matches, so use anchors for declarative patterns. Regex shape alone does not establish calendar validity.

Mistakes encountered: `**` is not Markdown emphasis inside Python regex; `r"[YYYY-MM-DD]"` is a character class, not a date template. Use a single backslash before a literal dot in a raw string.

## 6. JSON Schema and Annotated

JSON Schema is a language-independent declarative contract. Key keywords: `type`, `properties`, `required`, `anyOf`, `additionalProperties`, `pattern`.

Pydantic `model_json_schema()` generates a dictionary. Generating from the model reduces schema drift compared with manually maintaining two contracts.

Initial experiment actually produced all eight required fields, string/null alternatives, and `additionalProperties: false`. No patterns or calendar checks appeared because arbitrary Python field validators are not automatically translated into JSON Schema.

`Annotated[str, Field(pattern=...)]` attaches validation metadata to the underlying string type. Pydantic uses it for runtime validation and schema generation. Imperative validators describe how to validate; declarative constraints describe what is allowed. Provider enforcement of patterns must still be verified.

## 7. Corrected implementation at checkpoint

`src/intelligent_invoice_platform/invoice_schemas.py`

```python
import re
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

CurrencyCode = Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
MonetaryAmount = Annotated[str, Field(pattern=r"^-?[0-9]+\.[0-9]{2}$")]
ISODateString = Annotated[str, Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]


class InvoiceExtraction(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    invoice_number: str | None
    supplier_name: str | None
    invoice_date: ISODateString | None
    due_date: ISODateString | None
    currency: CurrencyCode | None
    net_amount: MonetaryAmount | None
    tax_amount: MonetaryAmount | None
    gross_amount: MonetaryAmount | None

    @field_validator("invoice_number", "supplier_name")
    @classmethod
    def validate_nonblank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Value must not be blank")
        return value

    @field_validator("invoice_date", "due_date")
    @classmethod
    def validate_date(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            parsed_date = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Date must be a valid YYYY-MM-DD date") from exc
        if parsed_date.isoformat() != value:
            raise ValueError("Date must use YYYY-MM-DD format")
        return value

    @field_validator("net_amount", "tax_amount", "gross_amount")
    @classmethod
    def validate_amount(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"-?[0-9]+\.[0-9]{2}", value):
            raise ValueError("Amount must be a decimal string with two fractional digits")
        return value

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[A-Z]{3}", value):
            raise ValueError("Currency must contain exactly three uppercase ASCII letters")
        return value
```

This is a compact equivalent of the last corrected example, not a verified copy of the local repository. Amount and currency validators largely duplicate declarative constraints; retained pending equivalence tests. Nonblank and calendar checks remain necessary in this design.

### Debugging lesson

The initial experiment warned that `validate_date` overrides an existing Pydantic validator. Duplicate method names in a Python class replace earlier definitions, potentially disabling validation. Use unique names and test each field. The corrected example has four unique validator names.

## 8. Experiment and acceptance tests

`experiments/schema_experiment.py`:

```python
import json
from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction


def main() -> None:
    print(json.dumps(InvoiceExtraction.model_json_schema(), indent=4))


if __name__ == "__main__":
    main()
```

Run from project root:

```powershell
uv run python experiments/schema_experiment.py
```

Expected after correction: no duplicate-validator warning; all eight fields required and nullable; additional properties false; patterns for dates, currency and amounts. Calendar and nonblank custom checks are not automatically exported.

Suggested deterministic tests (not yet executed): valid complete invoice; all-null invoice; omitted key; extra approved field; numeric amount; blank supplier; invalid leap date; compact date; lowercase currency; three-letter unassigned code (accepted by format-only policy); valid negative amount; one fractional digit; comma separator; exponent; NaN; Infinity; trailing newline; preserve valid original strings.

## 9. Interview questions and reference answers

1. **Required vs nullable?** Required means the key must exist; nullable means its value can be null. Both can apply simultaneously.
2. **Why require nullable fields?** To distinguish explicitly unavailable information from incomplete model output and maintain a predictable contract.
3. **Why is strict mode insufficient?** Correct types can contain invalid values, such as a string representing February 30.
4. **Why validate when the provider supports structured outputs?** Provider support varies, output can be incomplete, and custom/business constraints may not be represented in the supported schema. Independently validate at the application boundary.
5. **Can Pydantic prevent prompt injection?** Not entirely. It rejects contract violations, but schema-valid attacker-controlled values can survive. Source verification, deterministic business checks and authorization are needed.
6. **What is constrained decoding?** Restricting possible next tokens using a grammar or supported schema during inference, reducing structurally invalid output.
7. **Does constrained decoding eliminate hallucinations?** No. A fabricated invoice identifier can satisfy a string schema.
8. **What is schema drift?** Different representations of a contract becoming inconsistent over time. Generate schema from the application model to reduce duplication.
9. **Imperative vs declarative validation?** Imperative code defines validation steps; declarative metadata specifies constraints for a framework to enforce.
10. **Why use Annotated?** Reusable type metadata supports runtime validation and JSON Schema generation while retaining the underlying Python type.
11. **Can all Pydantic validators become JSON Schema?** No. Arbitrary Python code, external checks and many cross-field business rules cannot automatically be exported.
12. **Why is a date regex insufficient?** A simple format pattern does not check leap years or valid day/month combinations. Parse the calendar date independently.
13. **Why prefer Decimal over float for financial calculations?** Decimal represents decimal inputs exactly when constructed from strings, avoiding binary representation artifacts. Precision and rounding still matter.
14. **Why Decimal from strings?** Constructing from a float imports its existing binary approximation.
15. **Why not silently normalize invalid LLM output?** It hides contract failures and can alter source evidence; reject or explicitly route for review rather than silently repair.
16. **What does exception chaining provide?** A meaningful higher-level error while preserving the original cause for debugging.
17. **What is the difference between JSON mode and schema-constrained generation?** JSON mode targets valid JSON syntax; schema-constrained generation additionally targets a specified supported structure and constraints.
18. **Why prefer fullmatch over search?** Search can accept a valid substring in an otherwise invalid value; fullmatch requires the entire value to comply.

## 10. Handoff — next session

Progress: Steps 1–4.5 covered; final corrected schema output and local tests not yet confirmed. No provider changes have been made in this lesson yet.

1. Rerun the schema experiment with the corrected implementation and inspect the patterns and warning status.
2. Step 5: inspect existing gateway request schema and Ollama provider; design optional provider-neutral schema support, preserve ordinary generation, verify Ollama's installed capability, and independently validate responses. Do not assume every schema keyword is enforced.
3. Step 6: compare structured generation against frozen LLM-007 cases, including malformed output, missing information, ambiguity and injection; record structural and factual metrics separately.
4. Step 7: deterministic tests, code review, lint/type checks and interview revision.

Learning agreement: learner implements core changes manually, with concise theory, progressive hints and PR-style review. Full solutions are appropriate after an attempt or explicit request. No claim of production readiness or completed local testing.
