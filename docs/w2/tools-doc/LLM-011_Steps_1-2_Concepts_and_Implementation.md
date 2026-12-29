# LLM-011 — Tool Calling and Function Calling
## Steps 1–2: Fundamentals, contracts and implementation
Phase 2, Week 2 (overall Week 7) · Intelligent Invoice Platform

## 1. Learning objectives
Understand native tool calling, distinguish requests from execution, describe tools with JSON Schema, reuse Pydantic for runtime validation, and design read-only invoice tools.

## 2. Fundamentals
An LLM can generate a request to use a tool but does not execute the application's Python function. The application controls execution. Tools allow access to external information and operations, such as supplier records, duplicate invoice checks and purchase orders. We use synthetic in-memory records and read-only operations for this lesson; actual functions are not yet implemented.

```mermaid
sequenceDiagram
    participant A as Application
    participant M as LLM
    participant E as Tool executor
    A->>M: Messages and tool definitions
    M-->>A: Tool name and arguments
    A->>E: Validate and authorize request
    E-->>A: Execute allowed function and return result
    A->>M: Tool result
    M-->>A: Final answer or another tool request
```

This is the target workflow, not an implemented integration. Tool results are data, not trusted instructions. Limit repeated calls and enforce permissions in application code.

## 3. Structured output versus tool calling
| Aspect | Structured output | Tool calling |
|---|---|---|
| Purpose | Return structured data | Request an operation |
| Example | InvoiceExtraction JSON | lookup_supplier arguments |
| External interaction | Not inherent | Application executes function |
| Validation | Output schema and business checks | Argument schema, authorization and execution policy |

Mandatory deterministic financial validation should run directly in the application, not depend on the LLM choosing a tool. Valid arguments do not imply authorization or factual correctness.

## 4. Tool definition
A definition contains a name, description and parameter schema; it does not contain executable business logic. Ollama-style example:

```json
{
  "type": "function",
  "function": {
    "name": "lookup_supplier",
    "description": "Look up supplier registration information using the supplier's name.",
    "parameters": {
      "type": "object",
      "properties": {"supplier_name": {"type": "string", "minLength": 1}},
      "required": ["supplier_name"],
      "additionalProperties": false
    }
  }
}
```

The description helps the model select the tool; the parameters describe the accepted inputs. Native API representations differ across providers. Existing Qwen/Ollama native tool support still needs verification.

## 5. Pydantic as a single source of truth
`model_json_schema()` generates a schema for the model; `model_validate()` independently validates returned arguments before execution. Strict mode rejects inappropriate coercion; extra='forbid' rejects unknown fields; no defaults means required fields. `min_length=1` rejects empty strings but not whitespace-only strings. Runtime validation is necessary even if a provider advertises schema support. Arbitrary custom validators are not automatically represented in JSON Schema.

```mermaid
flowchart TD
    P[Pydantic argument model] --> S[model_json_schema]
    P --> V[model_validate]
    S --> L[Tool definition sent to LLM]
    L --> R[Requested arguments]
    R --> V
    V --> A[Authorization and allowlist]
    A --> E[Python function execution]
```

## 6. Proposed package structure
```text
src/intelligent_invoice_platform/tools/
    __init__.py
    schemas.py
    definitions.py
    invoice_tools.py
    registry.py
```
The first two modules describe contracts and definitions; invoice_tools.py will contain business functions and registry.py will control execution. The last two are planned, not implemented.

## 7. Argument schemas — reviewed implementation
File: `tools/schemas.py`. This retains the learner's explicit configuration with improved descriptions. Shared base class refactoring is optional.

```python
from pydantic import BaseModel, ConfigDict, Field


class LookupSupplierArguments(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    supplier_name: str = Field(min_length=1, description="The name of the supplier")


class CheckDuplicateInvoiceArguments(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    supplier_id: str = Field(min_length=1, description="Unique identifier of the supplier")
    invoice_number: str = Field(min_length=1, description="Invoice number assigned by the supplier")


class LookupPurchaseOrderArguments(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    purchase_order_number: str = Field(min_length=1, description="The purchase order number")
```

Optional DRY refactor: define `class ToolArguments(BaseModel): model_config = ConfigDict(strict=True, extra="forbid")` and inherit from it in each argument model, removing repeated configuration. This has not been confirmed in the learner's repository. Whitespace validation remains pending; reject blank strings before execution without silently changing identifiers.

## 8. Tool definitions — corrected implementation
File: `tools/definitions.py`.

```python
from intelligent_invoice_platform.tools.schemas import (
    CheckDuplicateInvoiceArguments,
    LookupPurchaseOrderArguments,
    LookupSupplierArguments,
)

LOOKUP_SUPPLIER_TOOL = {
    "type": "function",
    "function": {
        "name": "lookup_supplier",
        "description": (
            "Look up supplier registration information "
            "using the supplier's name."
        ),
        "parameters": LookupSupplierArguments.model_json_schema(),
    },
}

CHECK_DUPLICATE_INVOICE_TOOL = {
    "type": "function",
    "function": {
        "name": "check_duplicate_invoice",
        "description": (
            "Check whether an invoice with the specified invoice "
            "number has already been registered for the given supplier."
        ),
        "parameters": CheckDuplicateInvoiceArguments.model_json_schema(),
    },
}

LOOKUP_PURCHASE_ORDER_TOOL = {
    "type": "function",
    "function": {
        "name": "lookup_purchase_order",
        "description": (
            "Retrieve purchase order details using the "
            "specified purchase order number."
        ),
        "parameters": LookupPurchaseOrderArguments.model_json_schema(),
    },
}

INVOICE_TOOLS = [
    LOOKUP_SUPPLIER_TOOL,
    CHECK_DUPLICATE_INVOICE_TOOL,
    LOOKUP_PURCHASE_ORDER_TOOL,
]
```

## 9. Review findings
The learner correctly implemented all three schemas and definitions, names, required fields and registration list. Duplicate invoice description originally suggested looking up a supplier ID from an invoice number; corrected to checking existence for a supplier. Purchase order description originally suggested finding the number itself; corrected to retrieving details using the number. Descriptions are functional model guidance. Generating schemas from Pydantic reduces schema drift, but does not guarantee provider enforcement or correct tool selection. The list advertises tools; it is not an execution registry.

## 10. Suggested local checks (not executed)
```powershell
uv run ruff format src/intelligent_invoice_platform/tools
uv run ruff check src/intelligent_invoice_platform/tools
uv run mypy src/intelligent_invoice_platform/tools
uv run python -c "import json; from intelligent_invoice_platform.tools.definitions import INVOICE_TOOLS; print(json.dumps(INVOICE_TOOLS, indent=2))"
```
Verify three unique names, correct required keys, additionalProperties false, minLength 1. Test missing fields, wrong types, extra keys, empty strings and whitespace-only strings (currently a known gap). No local runtime results or native tool calls have been reported.

## 11. Roadmap and handoff
1. Fundamentals — covered.
2. Tool definitions and JSON Schema — covered, review corrections pending local verification.
3. Gateway support — next: inspect existing request/response/message contracts, verify model capability, support native tool requests and results without breaking ordinary or structured-output generation.
4. Tool registry and execution — allowlist, validation, read-only functions.
5. Tool calling workflow — bounded request/execute/result loop.
6. Security and authorization — permissions and untrusted data.
7. Experiment and interview preparation — real native calls and deterministic tests.

Progress: 2/7 learning steps covered (28.6%), not a production-readiness score. Future connections: MCP (Weeks 13–14), agents (Weeks 15–16), harness engineering (Week 17).
