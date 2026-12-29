# LLM-011 Step 3 — Native Ollama tool calling

**Tutor review · 29 December 2026 · Branch `tools`**

## Outcome

The local model selected the intended function and generated the exact synthetic argument values in **3 of 3 requests**. The gateway preserved each call, and the existing Pydantic argument models accepted all three. No business function ran. The experiment establishes that the application can receive a request for an action. It establishes nothing about the actual registration of a supplier, the existence of an invoice or the contents of a purchase order.

The implementation met the Step 3 scope. Ordinary generation and schema-constrained extraction still ran successfully. The full suite passed 159 tests.

## What changed and why

Previously, `LLMGateway.generate()` delegated to a provider that serialized internal messages directly, omitted tool definitions and read only response text. The gateway service and base provider interface remain unchanged. The Ollama adapter now handles both directions of translation.

1. **Schema declaration order.** Two test modules failed to collect because Python evaluated `Message.tool_calls` before `ToolCall` was defined. Moving `ToolCall` above `Message` resolved the import failure. The existing contract requires a nonblank function name and a dictionary of arguments. IDs default to `None`. Each response gets an independent list of calls.
2. **Outbound messages.** `_to_ollama_message()` copies role and content, nests assistant calls under the SDK's `function` field and sends `tool_name` for tool results. The role validators allow empty assistant content with calls and require a nonblank name on tool results. Internal IDs stay out of the SDK payload.
3. **Request configuration.** The adapter passes definitions through the SDK's native `tools` parameter. A nonempty tool list combined with a response schema raises `ProviderError` before dispatch. This is a deliberate gateway restriction for Step 3.

```python
response = await self._client.chat(
    model=request.model,
    messages=messages,
    options=options,
    stream=False,
    tools=request.tools,
    format=request.response_schema,
)
```

4. **Inbound normalization.** The provider preserves call order and flattens each SDK function into the shared gateway representation. An absent or empty collection produces an empty list.

```python
calls = [
    ToolCall(
        name=call.function.name,
        arguments=dict(call.function.arguments),
        id=getattr(call, "id", None),
    )
    for call in response.message.tool_calls or ()
]
```

Missing content becomes an empty string when calls exist. Missing content without calls raises `InvalidProviderResponseError`. SDK validation failures and malformed calls also map to that exception. The original model lookup, timeout, connection and HTTP error handling remains in place.

## Live experiment

The experiment offered all three `INVOICE_TOOLS` definitions on each independent request through `LLMGateway` and `OllamaProvider`. It used local `qwen2.5:3b` (model ID `357c53fb659c`), Ollama Python SDK 0.6.5 and temperature 0. The experiment captured the SDK response before normalization and checked each returned argument dictionary against the corresponding Pydantic model.

| Synthetic task | Actual function and arguments | Calls | Validation | Input / output / total tokens | Latency |
|---|---|---:|---|---:|---:|
| Verify supplier registration | `lookup_supplier(supplier_name="Muster GmbH")` | 1 | Passed | 315 / 23 / 338 | 29,043.87 ms |
| Check for a duplicate invoice | `check_duplicate_invoice(supplier_id="SUP-007", invoice_number="INV-123")` | 1 | Passed | 325 / 37 / 362 | 8,485.21 ms |
| Retrieve purchase order details | `lookup_purchase_order(purchase_order_number="PO-456")` | 1 | Passed | 317 / 27 / 344 | 6,214.17 ms |

Across all requests, Ollama reported 957 input and 87 output tokens, totaling **1,044 tokens**. The first request included 10.85 seconds of model loading. Provider timings include the experiment's SDK logging. These single observations cannot establish which task is faster.

### Evidence of native calling

The supplier request returned this SDK message before gateway normalization.

```json
{
  "role": "assistant",
  "content": "",
  "tool_calls": [
    {"function": {"name": "lookup_supplier", "arguments": {"supplier_name": "Muster GmbH"}}}
  ]
}
```

The corresponding gateway response was

```json
{
  "content": "",
  "model": "qwen2.5:3b",
  "provider": "ollama",
  "usage": {"input_tokens": 315, "output_tokens": 23, "total_tokens": 338},
  "latency_ms": 29043.87139994651,
  "finish_reason": "stop",
  "tool_calls": [
    {"name": "lookup_supplier", "arguments": {"supplier_name": "Muster GmbH"}, "id": null}
  ]
}
```

All three responses had empty text, a native call, a null normalized ID and finish reason `stop`. **Inspect `response.tool_calls` to detect requested actions.** A caller relying on text or finish reason alone would miss every request in this experiment. The [original experiment record](LLM-011_Step_3_Ollama_Tool_Calling.md) includes all three native messages and reproduction commands.

## Verification and backward compatibility

Results below come from the implementation run except for the provider-only rerun during report preparation. Test groups overlap.

| Check | Observed result |
|---|---|
| Baseline pytest | Two collection errors caused by the undefined `ToolCall` reference |
| Provider test file alone, rerun for this report | 27 passed in 1.19 seconds |
| Gateway schemas and provider tests together | 74 passed |
| Full pytest suite | 159 passed |
| Ruff format check | Four Python files already formatted |
| Ruff lint | All checks passed on those four files |
| mypy | No issues in four source files |
| Git whitespace check | No errors reported |

Pytest ran with `-p no:cacheprovider` after baseline cache-write warnings. The provider tests mock the client and require no server. They cover ordinary messages, single and multiple calls, tool results, absent calls, malformed calls, rejected combinations, SDK errors, generation options and schema validation.

- **Ordinary generation.** The live model answered `OK` with zero calls and 34 input plus 2 output tokens.
- **Structured extraction.** The existing invoice prompt and `InvoiceExtraction` schema produced a valid eight-field result. Seven values matched exactly. The supplier field was `Muster GmbH.` with a trailing sentence period. Schema validation alone cannot detect that discrepancy.
- **Request behavior.** The provider retains temperature, top-p, optional top-k, output limit, non-streaming mode, timing and token accounting. The SDK still receives the response schema through `format` for structured requests.

## Changed files and Git status

The working tree is on `tools`, tracking `origin/tools`. No changes were staged. The first five entries belong to the implementation and its original documentation. The last entry is this consolidation.

| Repository path | Git state | Purpose |
|---|---|---|
| `src/intelligent_invoice_platform/gateway/schemas.py` | Modified, already edited before Step 3 | Resolve declaration order and format the existing schemas |
| `src/intelligent_invoice_platform/gateway/providers/ollama_provider.py` | Modified | Adapt outbound messages, send tools and normalize responses |
| `experiments/tool_calling_experiment.py` | Untracked | Capture live SDK and gateway responses and validate arguments |
| `tests/test_ollama_provider.py` | Untracked | Exercise provider behavior and schema rules offline |
| `docs/w2/tools-doc/LLM-011_Step_3_Ollama_Tool_Calling.md` | Untracked | Record implementation details, live observations and reproduction steps |
| `docs/w2/tools-doc/LLM-011_Step_3_Implementation_Report.md` | Untracked | Consolidate the evidence for tutor review |

Other untracked files visible in the working tree were left untouched. They are listed separately to distinguish them from this implementation.

- `docs/w2/tools-doc/LLM-011_Step_3_Gateway_and_Tool_Calling_Revision.md`
- `docs/w2/tools-doc/LLM-011_Steps_1-2_Concepts_and_Implementation.md`
- `docs/w2/tools-doc/LLM-011_Steps_1-2_Interview_Questions_and_Answers.md`
- `src/intelligent_invoice_platform/tools/__init__.py`
- `src/intelligent_invoice_platform/tools/definitions.py`
- `src/intelligent_invoice_platform/tools/schemas.py`

## Remaining limitations and technical debt

- **Correlation.** SDK 0.6.5 supports result names but exposes no call ID field. A name alone cannot uniquely identify repeated calls to the same function.
- **Coverage.** Each live case produced a single call. Multiple calls were verified with mocks only. Three positive examples give no estimate of reliability on ambiguous requests or requests requiring no tool.
- **Validation.** The experiment chooses argument validators by function name. The provider checks the common call structure. Business correctness and authorization remain outside this verification.
- **Observability.** The experiment wraps the provider's private client method to capture SDK objects. A provider refactor could require updating that instrumentation. The captured messages reflect SDK parsing, not raw HTTP bytes.
- **Scope.** No registry, business execution, agent loop or endpoint was added. No new dependency, model download or paid API was required.
