# Interview preparation — Tool calling and LiteLLM

## 1. What is LLM tool calling?
The model returns a structured request to invoke an external function. The application validates arguments, checks permissions, executes the function and returns its result to the model. The model itself does not execute application code.

## 2. Why validate arguments if the model has a JSON Schema?
A schema guides or constrains generation, but runtime validation protects the application boundary. Valid shape does not establish truth, permissions or business validity. Use strict validation and independent authorization.

## 3. How do you detect a tool call?
Inspect normalized tool_calls, not text or finish reason alone. A valid assistant response may have empty content and one or more calls. Our earlier Ollama experiment returned stop even when calls were present.

## 4. Why are tool call IDs useful?
They correlate results with requests, especially when several calls target the same function. Providers differ in correlation support. Do not invent provider IDs or assume same-name calls are unambiguous.

## 5. How do you secure tool execution?
Allowlist tools, validate arguments, enforce permissions and tenant boundaries, use least privilege, bound execution and require approval for sensitive side effects. Treat model requests and tool results as untrusted. A prompt alone is not a security boundary.

## 6. Should every business rule be exposed as a tool?
No. Mandatory checks such as invoice arithmetic should execute directly and deterministically. Optional information retrieval is a better tool candidate. Model choice must not bypass mandatory controls.

## 7. Why use LiteLLM?
It reduces provider-specific API integration work through a common completion interface and normalized responses. It does not eliminate differences in model quality, capabilities, cost or latency.

## 8. SDK versus Proxy?
The SDK runs inside the application; the Proxy is a separately operated gateway server offering centralized access and management. Our prototype uses only the SDK to minimize infrastructure.

## 9. Why retain a custom gateway?
LiteLLM abstracts provider APIs, while our gateway owns application-specific request/response contracts, capability checks and error semantics. Dependency injection allows adapters to change without modifying business logic.

## 10. How do you handle unsupported provider capabilities?
Reject unsupported features explicitly or route to a compatible provider under an explicit policy. Never silently remove a required schema or tool definition. Test capability compatibility for each intended model.

## 11. How would you benchmark adapter overhead?
Use the same model, equivalent prompts and settings, controlled warm-up, repeated runs and alternating order. Record latency distributions, tokens and output quality. One sequential run per adapter is insufficient.

## 12. How would you diagnose an AttributeError after switching branches?
Check the active branch, working tree, history, actual imported module path and current schema definitions. Compare the expected contract against the runtime class. Recover missing changes safely and run regression tests rather than masking the symptom.

## 13. Does successful local LiteLLM inference prove multi-vendor support?
No. It proves the tested adapter/model path works. Other vendors require credentials, capability verification and separate tests. In our project, the standalone local call succeeded; the gateway comparison is currently blocked by a missing tools field.
