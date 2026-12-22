# Week 6 — LLM-001: Architecture and Pydantic revision

## 1. Portfolio delivery strategy

Combine reusable core engineering components with applied business applications. The proposed Weeks 6–8 project is an Intelligent Invoice Processing Platform, incorporating a multi-provider LLM gateway. LLM-001 is its initial token analysis component.

Delivery: theory → requirements → design → implementation → tests → evaluation → deployment → portfolio → interview preparation. Maintain feature branches, meaningful commits, README, architecture documentation, CI and tests. Aim for GitHub and live demo links; Vercel is an option for suitable workloads, not a guarantee of free inference or hosting for every component. Use synthetic sample data and document limitations. Only claim verified features and metrics on the CV.

## 2. Module architecture

- `schemas.py`: Pydantic data contracts and validation.
- `token_analyzer.py`: tokenizer selection, metric calculation and structured results.
- Future API module: HTTP request/response handling.
- `tests/test_token_analyzer.py`: behavioral tests.

Dependency direction: API → analyzer → schemas; API may also import schemas. Schemas should not import the analyzer or API. Mutual imports can cause partially initialized module errors.

Principles:
- Separation of Concerns: separate distinct responsibilities.
- Single Responsibility Principle: keep each component focused on a reason to change.
- DRY: avoid duplicated calculation logic.
- High cohesion: group related responsibilities.
- Loose coupling: minimize unnecessary dependencies.
- Open/Closed Principle: design for extension without unnecessary changes to existing components.

Replacing a tokenizer library should primarily affect the analyzer, dependencies and relevant tests, not the schema if the data contract stays unchanged.

## 3. Proposed function contract

```python
def analyze_text(text: str, encoding_name: str = "o200k_base") -> TokenAnalysis:
    ...
```

The default is proposed; callers can explicitly select an encoding. One call analyzes one encoding. Compare encodings through separate calls. Unsupported encodings must raise a meaningful ValueError, not silently fall back.

Character count uses `len(text)` (Unicode code points, not bytes or grapheme clusters). Word count uses `len(text.split())` (whitespace-separated units, not linguistic words). Token count depends on the selected tokenizer. Return None for the ratio when word count is zero; otherwise calculate token count / word count without explicit rounding. Formatting belongs to the presentation layer. Raw text counts are not exact API billing counts.

## 4. Static typing vs runtime validation

Python annotations alone neither reject nor warn about incorrect types. mypy and Pyright detect many mismatches before execution. Pydantic validates data at runtime, particularly at external input and output boundaries. A Pydantic return annotation does not automatically validate function arguments or return values.

```python
def greet(name: str) -> str:
    return f"Hello {name}"

print(greet(123))  # Executes: Hello 123
```

Pydantic v2 can explicitly validate function arguments:

```python
from pydantic import validate_call

@validate_call
def greet(name: str) -> str:
    return f"Hello {name}"

greet(123)  # ValidationError
```

Default Pydantic validation may coerce compatible values (e.g. "11" to int). Strict mode rejects such string-to-int coercion. Strict mode for our model is still a pending design decision. Static checks in CI do not replace runtime validation of untrusted API input.

## 5. Agreed field-level data contract

| Field | Type | Constraint |
|---|---|---|
| encoding_name | str | min_length=1 |
| character_count | int | ge=0 |
| word_count | int | ge=0 |
| token_count | int | ge=0 |
| tokens_per_word | float or None | ge=0, required but nullable |

Pydantic `Field()` parameters: ge (>=), gt (>), le (<=), lt (<), min_length, max_length. Avoid arbitrary upper limits without requirements.

Required but nullable:
```python
tokens_per_word: float | None = Field(ge=0)
```
Explicit None is accepted; omission is rejected. In contrast, `Field(default=None, ge=0)` allows omission. All five result fields should be explicitly supplied.

We chose `str = Field(min_length=1)` instead of a fixed `Literal` list for encoding names, to keep the schema extensible. This does not reject whitespace-only names or verify support; the analyzer must reject unsupported names.

## 6. Cross-field business validation

Type validation checks types; constraint validation checks ranges; business validation checks logical relationships.

- If word_count == 0, tokens_per_word must be None.
- If word_count > 0, tokens_per_word must equal token_count / word_count.

Examples:
| Words | Tokens | Ratio | Expected |
|---:|---:|---:|---|
| 0 | 0 | None | Valid |
| 0 | 1 | None | Valid (e.g. three spaces with o200k_base) |
| 0 | 1 | 2.5 | Invalid |
| 8 | 11 | None | Invalid |
| 8 | 11 | 1.375 | Valid |

`Field(ge=0)` cannot enforce relationships between fields. Pydantic v2 provides `@field_validator` for custom field validation and `@model_validator` for whole-model validation. Next lesson: implement an after-model validator. Implementation and tests have not yet been completed.

Industry example: an invoice with net EUR 100, tax EUR 19 and total EUR 150 has valid positive field values but violates the total = net + tax rule. In a real financial application use Decimal and explicit rounding/tolerance policies.

## 7. Interview revision

1. Why separate schemas and business logic? Focused responsibilities, reuse, testability and clear dependency direction.
2. What is a circular import? Modules importing one another, potentially accessing partially initialized modules.
3. Do Python type hints enforce types? No; use static checkers and runtime validation where appropriate.
4. Why use runtime validation even with mypy in CI? External input is not known to static analysis.
5. Required nullable vs default None? The former requires explicit input; the latter permits omission.
6. Why use a string rather than Literal for encoding names? Extensibility, with supported-name validation delegated to the analyzer.
7. Why is field validation insufficient? Individually valid values can violate cross-field invariants.
8. Why return None for zero words? The ratio is undefined, even if whitespace consumes tokens.

## 8. Current checkpoint

Week 6, Lesson 1, Checkpoint B: technical solution design. Field constraints and cross-field rules understood. Next: learn `@model_validator(mode="after")`, settle strict validation, implement the schema independently, then review and test before implementing the analyzer. No claim of completed implementation or passing tests.
