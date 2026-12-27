# LLM-008 — Steps 5–7: Theory, implementation and interview revision

Week 7 · Intelligent Invoice Platform · Continuation of Steps 1–4

## 1. Objective and architecture

Enforce a machine-readable extraction contract while retaining provider independence and independently validating model output. Eight required nullable string fields: invoice_number, supplier_name, invoice_date, due_date, currency, net_amount, tax_amount, gross_amount. No extra fields. Dates use YYYY-MM-DD and calendar validation; amounts use two decimal places; currency uses three uppercase ASCII letters (not full ISO 4217 membership verification). Preserve source values, even inconsistent ones. Missing or ambiguous values should be null.

```text
Untrusted invoice → prompt builder → LLMRequest(response_schema)
 → LLMGateway → OllamaProvider → constrained generation
 → raw JSON → Pydantic validation → typed InvoiceExtraction
 → future source verification / business validation / authorization
```

## 2. Gateway integration

In `gateway/schemas.py`, import `Any` from `typing` and add to the existing LLMRequest:

```python
response_schema: dict[str, Any] | None = None
```

None preserves the ordinary generation interface. A dictionary can carry nested JSON Schema. This type does not establish that the dictionary is a valid schema. Do not introduce invoice-specific dependencies into the gateway.

The current provider uses the Ollama Python SDK, not a manually constructed HTTP payload. In `gateway/providers/ollama_provider.py`, preserve existing options, error handling, latency and usage accounting:

```python
response = await self._client.chat(
    model=request.model,
    messages=messages,
    options=options,
    stream=False,
    format=request.response_schema,
)
```

Ollama's format parameter can represent JSON mode (`"json"`) or a schema dictionary. Our interface currently exposes the schema dictionary or None, not a separate JSON-mode flag. The structured request ran successfully locally; ordinary requests after this change and actual SDK wire serialization have not been independently tested. Future providers must explicitly reject unsupported structured-output requests rather than silently ignore them.

## 3. Constrained decoding and independent validation

A schema can constrain permitted tokens during generation, depending on inference-engine support. It is not a source of factual truth. Pydantic generates schema from declarative constraints, but arbitrary Python validators are not automatically represented. Calendar checks and other application-specific rules still require independent validation.

```python
schema = InvoiceExtraction.model_json_schema()
# Pass schema as LLMRequest(response_schema=schema, ...)
response = await gateway.generate(request)
try:
    invoice = InvoiceExtraction.model_validate_json(response.content)
except ValidationError as exc:
    print(exc)
```

`model_validate` accepts Python objects; `model_validate_json` parses and validates JSON; `model_dump` returns a dictionary; `model_dump_json` serializes JSON. Do not repair responses before scoring. The existing strict evaluator additionally rejects duplicate JSON keys and nonstandard constants; Pydantic validation alone should not be assumed to provide identical parsing behavior.

## 4. Controlled experiment design

Create `experiments/structured_output_experiment.py` and import DOCUMENTS, PROMPTS and evaluate from the existing prompt experiment. Keep the V1 prompt, Qwen 2.5 3B model, temperature 0, max output tokens 500, reference answers and documents unchanged. Fix malformed monetary regex in the evaluator to `r"-?[0-9]+\.[0-9]{2}"` if present; any change to scoring should be applied consistently to both baseline and comparison.

Refactor the single-case script into `async def run_experiment(gateway, case, version)` and call it sequentially:

```python
async def main() -> None:
    gateway = LLMGateway(OllamaProvider())
    for case in DOCUMENTS:
        await run_experiment(gateway, case, "V1")
```

For each case: build messages, generate schema, create request, await response, print raw response, independently validate, score original response and print latency/token usage. Catch Pydantic ValidationError per case so validation failures do not stop the suite. Provider errors can still terminate the script. Sequential awaits reduce contention; async does not imply concurrency.

Run: `uv run python -m experiments.structured_output_experiment`.

## 5. Deterministic testing (Step 7)

Create `tests/test_invoice_schemas.py` using the full code supplied in the lesson response. The proposed suite contains 40 collected cases: valid invoice, all-null invoice, eight missing-key cases, extra field, 22 invalid-value cases, negative amount, leap-year date, financial inconsistency, fabricated values, generated schema, JSON round-trip and malformed JSON.

- Fixtures supply fresh test data; parametrization covers multiple cases without duplicated functions.
- `pytest.raises(ValidationError)` checks rejection; assertions check successful behavior.
- Required nullable fields must be present even when null.
- Reject numeric amounts, malformed decimal strings, impossible dates, malformed currency codes and blank identifiers/names.
- Accept negative monetary values at extraction boundary (credit notes may use them).
- Accept structurally valid but inconsistent or fabricated values: these tests deliberately document the boundary, not desirable business outcomes.
- The generated schema must require all fields and forbid extra properties.

```powershell
uv run pytest tests/test_invoice_schemas.py -v
uv run ruff format tests/test_invoice_schemas.py
uv run ruff check tests/test_invoice_schemas.py
uv run mypy tests/test_invoice_schemas.py
uv run pytest -q
```

Expected 40 schema test cases, not a verified pass count. Gateway tests remain pending: default None, schema propagation, ordinary SDK call behavior, error mapping and unsupported provider capabilities. Earlier repository-wide lint/type issues were reported and not verified fixed.

## 6. Interview questions and answers

1. Why use a provider-neutral response_schema? To isolate provider-specific APIs inside adapters and preserve a common application interface.
2. Why default to None? Existing callers need not change; ordinary generation remains expressible.
3. Why validate after constrained decoding? Provider support may be incomplete, and custom validators or application rules may not be enforced during generation.
4. What is schema drift? Divergence between application validation and the schema supplied to the model. Generating schema from Pydantic reduces duplication but does not eliminate semantic differences.
5. Does schema enforcement eliminate hallucinations? No; a fabricated value can satisfy the schema.
6. Does structured output increase tokens? Not necessarily; the local experiment reported identical input token counts. Schema processing may occur outside the tokenized prompt.
7. Does it increase latency? It may add grammar overhead; actual latency also depends on caching, hardware and model loading. Repeated controlled measurements are necessary.
8. Validation vs evaluation? Validation checks contract compliance; evaluation measures correctness against reference answers.
9. Why sequential execution? Reduce shared inference-resource contention and simplify per-case comparisons.
10. Why separate extraction and business validation? Preserve source facts, isolate domain rules, support auditability and testability.
11. How do you mitigate indirect prompt injection? Treat documents as untrusted, constrain outputs, validate independently, verify evidence, apply deterministic rules and enforce authorization/human review before sensitive actions.
12. Why test accepted fabricated values? To document that schema validation is not evidence verification or authorization.

## 7. Handoff

Steps 5 and 6: local structured generation and five-case evaluation observed. Step 7: test code supplied, execution and gateway regression verification pending. No production-readiness claim. Next learning topic: LLM-009 PDF text ingestion, then scanned documents/OCR or vision as appropriate. Return to learner-first implementation: concise theory, one assignment, hints, review. LLM-010 will handle deterministic financial validation using Decimal.
