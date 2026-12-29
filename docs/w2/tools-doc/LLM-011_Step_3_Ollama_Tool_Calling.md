# LLM-011 Step 3 | Native Ollama tool calling

## Architecture and files

Previously LLMGateway delegated to OllamaProvider, which dumped internal messages directly, omitted definitions and read text only. Internal calls are flat, while Ollama nests each call under function. The gateway and provider interface remain unchanged.

- src/intelligent_invoice_platform/gateway/schemas.py moves ToolCall above Message to fix import-time evaluation. Existing role validators, optional schema and tools, and independent list defaults remain intact.
- src/intelligent_invoice_platform/gateway/providers/ollama_provider.py explicitly builds SDK messages, sends tools and normalizes calls in order. It retains non-streaming generation, sampling options, token accounting, timing and transport exceptions.
- experiments/tool_calling_experiment.py forwards real requests and prints SDK and gateway responses. The experiment alone checks selection and validates each argument dictionary against the corresponding existing Pydantic class.
- tests/test_ollama_provider.py replaces the client with a mock and covers both directions, malformed responses, unsupported capabilities, message rules, defaults and regression cases.

## Adapter decisions

The outbound conversion starts with only role and content. For example, each assistant call becomes

```python
NativeMessage.ToolCall(
    function=NativeMessage.ToolCall.Function(
        name=call.name, arguments=call.arguments
    )
)
```

On receipt the inverse mapping is

```python
ToolCall(name=call.function.name, arguments=dict(call.function.arguments),
         id=getattr(call, "id", None))
```

SDK 0.6.5 accepts mappings for tools and exposes tool_name for results. It has no call ID field. Internal IDs stay local and repeated calls to the same function cannot be uniquely correlated by name. Missing text becomes an empty string only with calls. Missing text without calls and invalid calls raise InvalidProviderResponseError. A nonempty tools list alongside a response schema raises ProviderError before dispatch. This is a gateway choice. Server rejections retain ResponseError as the cause.

## Local observations on 2026-12-29

Ollama qwen2.5:3b (357c53fb659c), default temperature 0, all three definitions offered on every independent request. Each native assistant message had empty content, one call and done_reason stop. Each normalized response had provider ollama, empty content, one call with null ID and finish_reason stop.

| Requested function | Actual arguments | Validation | Input / output / total | Latency ms |
|---|---|---|---|---:|
| lookup_supplier | supplier_name = Muster GmbH | valid | 315 / 23 / 338 | 29043.87 |
| check_duplicate_invoice | supplier_id = SUP-007, invoice_number = INV-123 | valid | 325 / 37 / 362 | 8485.21 |
| lookup_purchase_order | purchase_order_number = PO-456 | valid | 317 / 27 / 344 | 6214.17 |

Native SDK message payloads before normalization

```jsonl
{"role":"assistant","content":"","tool_calls":[{"function":{"name":"lookup_supplier","arguments":{"supplier_name":"Muster GmbH"}}}]}
{"role":"assistant","content":"","tool_calls":[{"function":{"name":"check_duplicate_invoice","arguments":{"supplier_id":"SUP-007","invoice_number":"INV-123"}}}]}
{"role":"assistant","content":"","tool_calls":[{"function":{"name":"lookup_purchase_order","arguments":{"purchase_order_number":"PO-456"}}}]}
```

All selections and values matched the prompts. The first request included 10.85 seconds of model loading. Timings include the experiment's SDK logging. Three samples demonstrate capability, with no estimate of reliability. Multiple calls were tested offline only.

## Verification and reproduction

Before changes pytest stopped with two collection errors from the undefined ToolCall reference. The sandbox also warned about pytest cache writes. With caching disabled the targeted suite passed 74 tests and the full suite passed 159. Ruff formatting and lint and mypy passed for four Python files.

Run from the repository root in PowerShell with the local Ollama server available for inference only.

```powershell
$files = 'src/intelligent_invoice_platform/gateway/schemas.py src/intelligent_invoice_platform/gateway/providers/ollama_provider.py experiments/tool_calling_experiment.py tests/test_ollama_provider.py'.Split(' ')
.venv/Scripts/pytest -p no:cacheprovider -q tests/test_gateway_schemas.py tests/test_ollama_provider.py
.venv/Scripts/pytest -p no:cacheprovider -q
.venv/Scripts/ruff format --check $files
.venv/Scripts/ruff check $files
.venv/Scripts/mypy $files
ollama list
.venv/Scripts/python -m experiments.tool_calling_experiment
```

The separate text smoke test returned OK with no calls. InvoiceExtraction validated all eight fields. The model included the sentence-ending period in the supplier name, returning "Muster GmbH.". The other seven values matched.

```powershell
@'
import asyncio
from intelligent_invoice_platform.gateway.providers.ollama_provider import OllamaProvider
from intelligent_invoice_platform.gateway.schemas import LLMRequest, Message
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_prompts import build_invoice_messages, SYSTEM_PROMPT_V1
from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction
async def run():
    g=LLMGateway(OllamaProvider())
    model='qwen2.5:3b'
    print(await g.generate(LLMRequest(model=model,messages=[Message(role='user',content='Reply with OK only.')])) )
    doc='Supplier: Muster GmbH. Invoice number INV-123. Invoice date 2026-01-01. Due date 2026-02-01. Net EUR 100.00 Tax EUR 19.00 Gross EUR 119.00'
    r=await g.generate(LLMRequest(model=model,messages=build_invoice_messages(doc,SYSTEM_PROMPT_V1),response_schema=InvoiceExtraction.model_json_schema()))
    print(InvoiceExtraction.model_validate_json(r.content))
asyncio.run(run())
'@ | .venv/Scripts/python -
```

## Interview notes

- Why isolate adaptation? Only the provider needs to understand vendor-specific nesting. Callers can reuse the same request and response types.
- How do you detect a requested action? Inspect tool_calls. Every observed finish reason was stop, even with a call.
- How do you diagnose a failure? Compare the native message with the normalized response. A missing call in the native message points to generation or request configuration. A valid native call lost in translation indicates an adapter defect.
- What does validation prove? It checks argument shape and constraints. A valid supplier name can still refer to the wrong entity. No registry, dispatch, business lookup or follow-up generation was involved.
