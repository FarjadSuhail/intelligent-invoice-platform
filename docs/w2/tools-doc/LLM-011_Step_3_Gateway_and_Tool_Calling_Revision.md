# LLM-011 — Step 3: Gateway and Native Tool Calling

Phase 2, Week 7 | Intelligent Invoice Platform

## Scope and status

This revision covers gateway contracts, cross-field validation, provider adaptation and the planned native tool calling verification. The learner implemented initial request/response changes and received corrected ToolCall and Message implementations. Provider integration and live verification are delegated to Codex. No new test or experiment results are established yet.

## 1. Functional requirements

| ID | Requirement |
|---|---|
| FR-011-01 | Optional tool definitions in requests |
| FR-011-02 | Normalized tool calls in responses |
| FR-011-03 | Multiple calls per response |
| FR-011-04 | Tool results in conversation history |
| FR-011-05 | Native Ollama translation |
| FR-011-06 | Backward compatibility |
| FR-011-07 | Explicit unsupported capability handling |
| FR-011-08 | Execution outside the gateway |

## 2. Architecture

```mermaid
flowchart TD
 A[Application] --> B[LLMRequest: messages, tools, config, schema]
 B --> C[LLMGateway]
 C --> D[OllamaProvider adapter]
 D --> E[Native Ollama API]
 E --> F[Normalize native response]
 F --> G[LLMResponse: content, usage, tool calls]
 G --> H[Future allowlisted executor]
```

The gateway transports requests and responses. The application owns authorization, argument validation and business execution. A tool request is not an executed operation.

```mermaid
sequenceDiagram
 participant A as Application
 participant L as LLM
 participant T as Tool executor (future)
 A->>L: Messages and definitions
 L-->>A: Tool calls
 A->>T: Validate, authorize, execute
 T-->>A: Tool results
 A->>L: Assistant calls and tool results
 L-->>A: Final answer or further calls
```

Only the first request and normalized response are in the current experiment scope.

## 3. Gateway contracts

In `src/intelligent_invoice_platform/gateway/schemas.py`, define ToolCall before Message and LLMResponse. Merge these imports with existing imports.

```python
from typing import Any, Literal, Self
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

class ToolCall(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    name: str = Field(min_length=1)
    arguments: dict[str, Any]
    id: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Tool name must not be blank")
        return value

class Message(BaseModel):
    model_config = ConfigDict(strict=True)
    role: Literal["system", "user", "assistant", "tool"]
    content: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_name: str | None = None
    tool_call_id: str | None = None

    @model_validator(mode="after")
    def validate_message(self) -> Self:
        if self.role == "assistant":
            if not self.content.strip() and not self.tool_calls:
                raise ValueError("Assistant message requires content or tool calls")
        elif not self.content.strip():
            raise ValueError("Content must not be blank")

        if self.role != "assistant" and self.tool_calls:
            raise ValueError("Only assistant messages can contain tool calls")

        if self.role == "tool":
            if self.tool_name is None or not self.tool_name.strip():
                raise ValueError("Tool name is required")
            if self.tool_call_id is not None and not self.tool_call_id.strip():
                raise ValueError("Tool call ID must not be blank")
        else:
            if self.tool_name is not None:
                raise ValueError("Only tool messages can contain a tool name")
            if self.tool_call_id is not None:
                raise ValueError("Only tool messages can contain a tool call ID")
        return self
```

Add to existing LLMRequest (preserve other fields):

```python
tools: list[dict[str, Any]] | None = None
```

Add to existing LLMResponse:

```python
tool_calls: list[ToolCall] = Field(default_factory=list)
```

The raw tool definition dictionaries currently follow the Ollama/OpenAI-style function envelope; this is not yet a fully provider-neutral tool definition abstraction. The argument dictionary is not itself validation against a particular tool's schema.

### Code review lessons

- Python identifiers are case-sensitive: Toolcall is not ToolCall.
- Define referenced classes before use with ordinary Python 3.12 annotation evaluation; postponed annotations are another option.
- `str | None` is required but nullable; `str | None = None` is omittable and nullable.
- `min_length=1` does not reject whitespace-only strings.
- `default_factory=list` explicitly creates independent lists.
- Cross-field rules belong in an after-model validator returning self.
- Existing message construction is preserved, but exact serialized shape changes; tests must account for this.

| Role | Content | Calls | Tool name | Result call ID |
|---|---|---|---|---|
| system/user | Nonblank | Forbidden | Forbidden | Forbidden |
| assistant | Nonblank or calls | Allowed | Forbidden | Forbidden |
| tool | Nonblank | Forbidden | Required | Optional |

## 4. Adapter design pattern

Serialization converts objects into transferable representations. Adaptation translates structures and semantics between interfaces. The gateway must not leak SDK objects into business code.

Internal call:

```json
{"name":"lookup_supplier","arguments":{"supplier_name":"Muster GmbH"},"id":null}
```

Illustrative Ollama call:

```json
{"function":{"name":"lookup_supplier","arguments":{"supplier_name":"Muster GmbH"}}}
```

`model_dump(exclude_none=True)` alone cannot perform this nesting transformation.

### Outbound translation — proposed baseline

Inside OllamaProvider:

```python
@staticmethod
def _to_ollama_message(message: Message) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "role": message.role,
        "content": message.content,
    }
    if message.tool_calls:
        payload["tool_calls"] = [
            {"function": {"name": call.name, "arguments": call.arguments}}
            for call in message.tool_calls
        ]
    if message.role == "tool":
        payload["tool_name"] = message.tool_name
    return payload
```

This is a teaching baseline, not verified against the installed SDK. Inspect native support for tool names, IDs and result correlation. Do not silently drop IDs where they are required. If correlation cannot be guaranteed, restrict unsupported workflows explicitly.

A static method needs neither self nor cls. An instance method accesses instance state; a class method receives cls. The underscore marks an internal implementation convention.

### Native request — proposed baseline

```python
response = await self._client.chat(
    model=request.model,
    messages=[self._to_ollama_message(m) for m in request.messages],
    options=options,
    stream=False,
    format=request.response_schema,
    tools=request.tools,
)
```

Preserve existing error handling, latency measurement, token accounting and generation options. Verify SDK typing and supported capabilities. Do not combine tools and structured output in the initial experiment; reject unsupported combinations explicitly.

### Inbound translation — proposed baseline

```python
tool_calls: list[ToolCall] = []
for native_call in response.message.tool_calls or []:
    tool_calls.append(ToolCall(
        name=native_call.function.name,
        arguments=native_call.function.arguments,
    ))
# Add tool_calls=tool_calls to the existing LLMResponse constructor.
```

Preserve IDs if supported. Validate malformed responses and map errors consistently to gateway exceptions. `or []` handles None and empty collections; it does not validate malformed values. Never execute calls inside the adapter.

## 5. Verification plan

Deterministic tests should use mocked SDK responses and cover ordinary messages, single/multiple calls, tool results, no calls, malformed calls, role validation, request forwarding, structured output preservation and ordinary generation compatibility. Tests should not require a live model.

Live experiment: `experiments/tool_calling_experiment.py`, run from repository root with `uv run python -m experiments.tool_calling_experiment`. This file is planned, not yet verified to exist.

Use local qwen2.5:3b initially, synthetic data, temperature 0, existing tool definitions. Record actual SDK/model versions, latency, usage, finish reason, normalized calls and argument validation. No execution of business tools.

| Case | Expected tool | Expected arguments | Actual result |
|---|---|---|---|
| TC-T01 | lookup_supplier | supplier_name=Muster GmbH | Pending |
| TC-T02 | check_duplicate_invoice | supplier_id=SUP-001, invoice_number=RE-2026-042 | Pending |
| TC-T03 | lookup_purchase_order | purchase_order_number=PO-2026-001 | Pending |

Example prompts should explicitly supply these identifiers and ask for the relevant lookup. Evaluate expected tool selection, exact arguments, schema validity and unexpected calls separately. Three cases are smoke tests, not evidence of general reliability. A provider rejection is a capability finding, not necessarily an adapter bug. Do not fabricate calls or replace native calling with prompt-based JSON. No model downloads or paid APIs without approval.

Regression: ordinary generation and schema-constrained extraction should still work. Run targeted tests and `uv run pytest -q`; run Ruff and mypy on changed files. Existing unrelated repository failures must be distinguished from regressions.

## 6. Interview questions and answers

1. **Why keep tool execution outside the gateway?** The gateway communicates with models; execution requires application-specific policies, permissions and business logic.
2. **Why use default_factory=list?** It explicitly constructs an independent list for each instance. Pydantic also copies many mutable defaults.
3. **Why normalize native calls?** To reduce provider coupling and simplify switching adapters.
4. **Why can assistant content be empty?** The assistant may return tool calls rather than text.
5. **Does tool calling require multiple inference requests?** A complete tool-assisted answer typically needs selection and a follow-up with results; the initial selection alone needs only one.
6. **Why model-level validation?** Validity depends on combinations of role, content and metadata.
7. **Why introduce a tool role?** To distinguish application-produced results from user and assistant messages.
8. **Why use call IDs?** To correlate results with individual requests, especially repeated calls to the same function.
9. **Does a valid ToolCall prove the tool exists?** No. The registry must check existence, arguments and authorization.
10. **What is cross-field validation?** Validation of relationships among fields in a model.
11. **What does model_validator(mode="after") do?** Runs after field validation on the constructed model.
12. **Why return self?** The after-validator returns the validated model; Self denotes the current class type.
13. **What is the adapter pattern?** A structural pattern translating incompatible interfaces into a compatible contract.
14. **Why not use SDK models everywhere?** That tightly couples business logic to a vendor.
15. **Serialization versus adaptation?** Serialization represents data; adaptation translates interface structure and meaning.
16. **Why not model_dump(exclude_none=True)?** Removing nulls does not transform nested fields or provider semantics.
17. **Why separate inbound and outbound translation?** Independent responsibilities, tests and maintenance.
18. **Why a static method?** Translation requires no instance or class state.
19. **Should the provider execute tools?** No; it returns normalized requests for application-controlled execution.
20. **What if the model lacks tool support?** Report the capability limitation or provider error explicitly, without claiming success.
21. **Nullable versus optional?** Nullable permits None; an omittable field has a default.
22. **What does or [] do?** Supplies an empty list for falsy values; it is not schema validation.
23. **Does valid argument structure authorize execution?** No. Authentication, authorization and business policy are separate.
24. **What is backward compatibility here?** Existing callers can still construct ordinary requests and receive text or structured output, with behavior verified by regression tests.

## 7. Acceptance and next lesson

Step 3 is complete only after implementation review and verification. Record partial or blocked status if the local model lacks native tool calling. No live success or test pass is claimed in this revision. Tool argument whitespace checks and provider-neutral definition abstraction remain potential follow-up work.

Next: Step 4 — implement synthetic read-only business functions, allowlisted registry, argument validation and controlled execution manually. Do not start it as part of the delegated adapter task.
