# LLM-006 --- Interview Questions and Revision

Use these questions for spoken interview practice. Explain the tradeoff, then cite the invoice gateway example. Do not claim pending features are implemented.

## Architecture

**1. Why use an LLM gateway?** Centralize provider-independent contracts and shared policies; reduce SDK coupling. Our current gateway delegates to one injected provider; routing and fallback are future work.

**2. What is the Adapter pattern?** Translate incompatible interfaces. OllamaProvider maps max_output_tokens to num_predict and maps prompt_eval_count to input_tokens.

**3. Dependency inversion versus injection?** Inversion means depending on abstractions; injection is the mechanism of supplying a dependency externally. LLMGateway accepts BaseLLMProvider in its constructor.

**4. Composition versus inheritance?** Gateway contains a provider; OllamaProvider inherits the abstract contract. Composition allows replacement without rewriting gateway logic.

**5. Why ABC and abstractmethod?** Prevent instantiation when required methods are absent. They do not prove semantic correctness or return types.

**6. Why Pydantic and mypy?** Runtime validation and static analysis address different failure modes. A validated schema does not guarantee factual correctness.

**7. Why default_factory?** Construct independent nested defaults and avoid sharing mutable state.

## Inference and transport

**8. Why AsyncClient?** Nonblocking network waits allow other event-loop tasks to proceed. It does not guarantee parallel inference or unlimited concurrency.

**9. Why reuse the client?** Connection pooling and reduced setup overhead. Reuse one client per provider instance, not necessarily one connection; close resources during application shutdown.

**10. Why omit top_k when None?** Preserve provider defaults. Explicit unsupported settings should be rejected rather than silently ignored.

**11. Why perf_counter?** Monotonic elapsed-time measurement; convert seconds to milliseconds. Client latency includes network, server queue and inference.

**12. What causes cold-start latency?** Loading weights and allocating memory. First raw experiment reported 10.01 seconds loading out of 16.28 seconds server duration. Connection reuse is a separate optimization.

**13. How measure generation throughput?** Output tokens divided by generation duration in seconds. First raw experiment: 33 / 4.61819 = 7.15 tokens/s. Do not confuse this with output tokens divided by end-to-end latency.

**14. Why distinguish None from zero usage?** None is unknown; zero is a measured value. Sum only when both counts are available.

**15. Is an HTTPX timeout a strict deadline?** No; it governs network operation timeouts. A separate overall deadline policy may be required.

## Reliability and context

**16. Why custom exceptions?** Stable application-facing error categories across SDKs. Catch specific errors or their shared ProviderError base.

**17. What does raise ... from exc do?** Preserves original cause for debugging while exposing a normalized exception. Sanitize user-facing errors and logs.

**18. What is the difference between 404 and connection failure?** 404 means a server responded; a connection failure means communication could not be established or maintained. Our endpoint maps missing-model 404 to ModelNotFoundError.

**19. How handle oversized invoice prompts?** Reject explicitly by default. Never silently truncate financial information or reduce output budget. A deliberate chunking strategy can be designed separately.

**20. Why not count Qwen tokens with tiktoken?** Tokenizer vocabularies and chat templates differ. Use compatible tokenizer and effective context configuration. Actual usage after inference is not preflight validation.

**21. Is context enforcement already active?** No. A callable validation method exists by learner report; generate delegates without automatic preflight checks.

**22. How test an async provider without a model?** Mock SDK chat using AsyncMock, assert awaited parameters and normalized response, simulate exceptions. Use fake provider for gateway tests. Automated provider coverage is deferred, not completed.

## Benchmark and applied engineering

**23. What did your benchmark show?** Five repeated synthetic German invoice requests: first 17.09 s, subsequent average 7.17 s, 58.1% lower latency. Each consumed 82 input and 51 output tokens. Single machine, single model, no concurrent load.

**24. Can you conclude the model is deterministic?** No. Five identical outputs at temperature zero are an observation, not a guarantee across runtime or model changes.

**25. What was wrong with the generated invoice JSON?** Markdown fences, camelCase field names and string amount. Values were extracted but contract not enforced. Structured outputs and deterministic validation are next.

**26. How would you compare local and cloud models fairly?** Fixed labeled dataset, consistent task and output schema, record model/config/hardware, separate cold and warm runs, measure accuracy, schema validity, latency, throughput, cost and privacy constraints. Use enough runs and document uncertainty.

**27. Would you retry a missing model?** Generally not without correcting configuration. Transient errors may justify bounded retry with backoff; avoid retrying every failure. Fallback must respect data policy and authorization.

**28. Is valid JSON enough for invoices?** No. Validate required fields, types, currency, totals, tax rules and consistency. Use Decimal for monetary calculations and human review for ambiguous cases.

## Portfolio interview pitch

I implemented a provider-agnostic asynchronous Python LLM gateway using Pydantic contracts, an abstract provider interface and an Ollama adapter. I normalized token usage, latency and provider errors, and verified real local inference plus missing-model, connection and timeout failures. A five-request baseline showed 17.09 seconds for the first request and 7.17 seconds average for subsequent requests. The experiment exposed structured-output issues that motivate the next invoice extraction phase. Automated provider tests, automatic context enforcement and multi-provider routing are still pending.
