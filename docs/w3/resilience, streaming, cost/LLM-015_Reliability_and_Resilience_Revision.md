# LLM-015 — Reliability and Resilience

Week 3, Session 3 | Consolidated revision

## Learning outcome
Implement bounded retries, timeouts and fallback around an existing asynchronous LLM gateway without changing provider implementations. The learner confirmed implementation and experiment completion; actual logs, timings and assertion results were not supplied.

## Core concepts

- Retry: repeat an operation against the same target after an eligible temporary failure.
- Fallback: switch to an alternative target after eligible failure. Models must support the requested capabilities and should have independent failure domains.
- Connection timeout: limit connection establishment. Read timeout: limit waiting for incoming data. Attempt timeout: limit an individual generation. Overall deadline: bound the entire operation, including backoff and fallback.
- Exponential backoff: `min(max_delay, base_delay * 2 ** (failed_attempt - 1))`, where failed_attempt starts at 1.
- Full jitter: sample uniformly between zero and the calculated delay to reduce synchronized retry storms.
- Retry amplification: three layers with three attempts each can produce 27 downstream attempts. Disable overlapping retry policies where possible.
- Client cancellation does not guarantee remote inference stops. Repeated requests may incur additional costs or side effects.

## Architecture

Application → ResilientLLMGateway → LLMGateway → BaseLLMProvider → OllamaProvider / LiteLLMProvider.

The wrapper uses the decorator pattern for the generate interface. It does not implement every gateway method or automatically satisfy functions typed as LLMGateway. Dependency injection allows a fake provider for tests.

## Implementation reference

Files: `src/intelligent_invoice_platform/gateway/resilience.py` and `experiments/resilience_experiment.py`.

RetryConfig is a strict, frozen Pydantic model with extra fields forbidden and nonfinite numbers rejected.

| Setting | Default |
|---|---:|
| max_attempts | 3 (initial + two retries) |
| attempt_timeout_seconds | 60.0 |
| overall_timeout_seconds | 180.0 |
| base_delay_seconds | 1.0 |
| max_delay_seconds | 10.0 |
| jitter | True |

These are local development defaults, not production SLOs.

Retry only ProviderConnectionError and ProviderTimeoutError. Fallback also allows ModelNotFoundError, which skips same-target retries. Generic ProviderError, invalid responses and programming errors propagate. HTTP 429 and transient 5xx need more granular error normalization before being safely retried; honor Retry-After when implemented.

```python
# Core control flow (excerpt, not a standalone module)
async def generate(self, request):
    try:
        async with asyncio.timeout(self._config.overall_timeout_seconds):
            return await self._generate_with_fallback(request)
    except TimeoutError as exc:
        raise ProviderTimeoutError(
            "LLM request exceeded its overall deadline"
        ) from exc
```

Each `_generate_once(gateway, request)` uses a nested `asyncio.timeout` and translates timeout errors. `_generate_with_retries` loops over bounded attempts, catches only eligible errors, logs attempt and delay, and awaits `asyncio.sleep(delay)` between attempts. Bare `raise` preserves the final exception. `_generate_with_fallback` catches eligible primary errors and invokes the fallback once. Constructor requires fallback gateway and nonblank model together. `request.model_copy(update={"model": fallback_model})` preserves the original request; updates are not revalidated by Pydantic. No fallback time is reserved. The outer deadline can expire before fallback starts.

## Simulated experiment

Run `uv run python -m experiments.resilience_experiment`.

Fake provider counts attempts, optionally sleeps, consumes a list of simulated exceptions and returns a normalized LLMResponse. Jitter is disabled for predictable delays. Normal test settings: 3 attempts, 0.5 s attempt timeout, 3 s overall deadline, 0.1 s base delay, 0.5 s cap. TC-006 uses a 0.2 s overall deadline and 5 s simulated delay.

| Case | Expected primary attempts | Expected fallback attempts | Expected outcome | Approximate expected elapsed |
|---|---:|---:|---|---:|
| TC-001 Immediate success | 1 | 0 | Primary success | 0 ms |
| TC-002 Temporary connection failure | 2 | 0 | Primary success | 100 ms |
| TC-003 Retry exhaustion | 3 | 1 | Fallback success | 300 ms |
| TC-004 Model unavailable | 1 | 1 | Fallback success | 0 ms |
| TC-005 Permanent error | 1 | 0 | ProviderError | 0 ms |
| TC-006 Overall deadline | 1 | 0 | ProviderTimeoutError | 200 ms |

Assertions check attempt counts, expected exception type or response provider/model, and preservation of the original request model. These are expected results, not measured results. User confirmed completion without sharing logs.

## Interview questions and answers

1. **Which failures should be retried?** Temporary network failures, timeouts, transient rate limits and server failures, subject to idempotency and budget. Do not retry malformed requests or invalid credentials unchanged.
2. **Why backoff and jitter?** Backoff reduces pressure on an overloaded service; jitter spreads retries across time.
3. **Attempt timeout versus deadline?** The former limits one attempt; the latter covers the entire operation including waits and fallback.
4. **What is retry amplification?** Independent retry layers multiply downstream attempts. Centralize policy and account for SDK retries.
5. **How design fallback?** Use compatible models in independent failure domains, restrict eligible errors, enforce budgets and evaluate output quality.
6. **Does timeout stop remote inference?** Not necessarily; cancellation is cooperative and remote work may continue.
7. **Why a decorator?** It adds reliability behavior without modifying provider-specific code and preserves the generate signature.
8. **Why fake providers?** They make failure scenarios repeatable without network dependencies, paid calls or model downloads.

## Limitations and deferred work

- No real outage or cross-vendor fallback verification. Native Ollama and LiteLLM currently share the same server.
- No separate per-attempt timeout recovery test, fallback failure test, statistical jitter test or comprehensive pytest suite in this lesson.
- No dedicated rate-limit/5xx mapping, Retry-After support, circuit breaker or distributed rate limiting.
- No reserved fallback budget; cancellation is cooperative, not a hard remote deadline.
- Response latency and token usage describe the successful attempt, not total operation time or failed-attempt costs.
- Fallback compatibility, data governance and idempotency require explicit policy in production.
- FastAPI and invoice service integration deferred; wrapper used in experiments only.
- Ruff/mypy commands were provided and learner confirmed implementation, but logs were not supplied.

Learning scope closed. Next: streaming and cost management.
