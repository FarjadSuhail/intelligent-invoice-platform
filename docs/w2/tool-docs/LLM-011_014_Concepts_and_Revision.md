# Revision — Tool calling and LiteLLM

## Tool calling (LLM-011)
A model proposes a function call with arguments; the application validates, authorizes and executes it. The model does not itself execute the function. A complete loop sends the tool result back to the model for another inference. Our earlier lesson verified native call generation, not execution or a complete loop.

### Flow
Application → model (messages + tool definitions) → requested calls → argument validation and authorization → application execution → tool result messages → model → final answer. Bound the number of iterations and execution time. Treat document text and tool results as untrusted. Mandatory financial validation should run deterministically, not depend on the model choosing a tool.

### Tool definitions and contracts
A function definition contains name, description and JSON Schema parameters. Pydantic argument models generate schemas via model_json_schema(); runtime model_validate still matters. Strict types and extra='forbid' constrain shape, not authorization or factual accuracy. Use explicit nonblank validation for strings; min_length alone permits whitespace.

Internal ToolCall: name, arguments, optional id. LLMRequest.tools defaults to None. LLMResponse.tool_calls defaults to an independent empty list. Assistant messages may contain calls with empty text; tool messages carry results and correlation metadata. Inspect tool_calls rather than relying on finish_reason. Ollama's installed SDK previously exposed tool_name for results without reliable call IDs; repeated same-name calls can therefore be ambiguous.

Three synthetic tools: lookup_supplier, check_duplicate_invoice, lookup_purchase_order. All are read-only definitions; execution and authorization were deferred.

## LiteLLM (LLM-014)
LiteLLM SDK normalizes provider APIs into a common interface. Proxy is a separate server for centralized access, routing and budgets; not needed in this prototype. Our LLMGateway retains application contracts and policies; BaseLLMProvider is the adapter interface. OllamaProvider and LiteLLMProvider are interchangeable at the gateway boundary only for supported capabilities.

Native model identifier: qwen2.5:3b. LiteLLM identifier: ollama_chat/qwen2.5:3b. Local API base: http://localhost:11434. Use acompletion for asynchronous generation. Normalize choices[0].message.content, usage.prompt_tokens, usage.completion_tokens, usage.total_tokens and choices[0].finish_reason into internal LLMResponse. Measure elapsed latency with perf_counter. Map provider errors into the gateway exception hierarchy. Explicitly reject unsupported features rather than silently dropping them.

Current manual adapter scope: text generation, temperature, top_p, max output tokens, usage, latency and error mapping. Tool calls, tool history, top_k and structured outputs are explicitly rejected for now. Structured output is the next manual lesson after recovery. num_retries=0 keeps retries disabled at the adapter call; do not assume every underlying transport behavior is controlled by this alone.

## Observed results and limits
Earlier native Ollama tool experiment (reported by Codex): 3/3 expected calls, 3/3 valid argument sets, no execution. All had empty content, stop finish reason and null IDs. This is limited positive-case evidence, not a reliability estimate. Current branch may not contain that work.

Current LiteLLM standalone experiment (user output): qwen2.5:3b, 39 input tokens, 49 output tokens, 88 total, 20286.51 ms. Connectivity verified. Gateway comparison blocked by missing LLMRequest.tools. Root cause not yet established. Two adapters using the same model do not verify cross-vendor compatibility; a single sequential comparison cannot establish overhead.

## Recovery lesson
Inspect branch history, working tree and runtime import path before modifying contracts. Restore missing functionality rather than hiding the mismatch with getattr defaults. Preserve existing work and verify both old and new paths. Do not claim recovery until tests and relevant experiments actually run.
