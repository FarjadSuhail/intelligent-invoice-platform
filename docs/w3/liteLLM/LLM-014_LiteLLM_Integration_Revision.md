# LLM-014 --- LiteLLM Integration: Revision and Interview Preparation

## Learning objective

Integrate a unified LLM SDK into the existing Intelligent Invoice Platform without changing the gateway or invoice business logic. This lesson was implemented manually, with a limited recovery task for missing tool-related schemas.

## 1. Essential concepts

-   **LiteLLM SDK:** unified completion interface across supported model providers. `completion()` is synchronous; `acompletion()` is asynchronous.
-   **LiteLLM Proxy:** separate server for centralized model access, routing, budgets and governance. Not deployed in this lesson.
-   **Adapter pattern:** translate application requests into provider-specific parameters and normalize responses and exceptions.
-   **Dependency injection:** supply a `BaseLLMProvider` implementation to `LLMGateway` at construction time.
-   **Open/Closed Principle:** add a provider without changing the gateway implementation.
-   **Dependency inversion:** business logic depends on application abstractions rather than concrete vendor SDKs.
-   **Capability compatibility:** a common API does not guarantee equivalent tool calling, structured outputs, context limits or model quality.

## 2. Architecture

``` text
Invoice service / application
          |
      LLMGateway
          |
    BaseLLMProvider
       /       \
OllamaProvider  LiteLLMProvider
       |             |
  Ollama SDK     LiteLLM SDK
       \             /
       Local Ollama server
          qwen2.5:3b
```

Both paths use the same local model; this is adapter interoperability, not verified cross-vendor interoperability.

## 3. Implementation and reproduction

Install with `uv add litellm`.

The new adapter is `src/intelligent_invoice_platform/gateway/providers/litellm_provider.py`. It implements `BaseLLMProvider.generate`, translates messages, measures latency with `perf_counter`, normalizes token usage and returns `LLMResponse`. It maps timeout, connection, not-found and API errors to the existing gateway exception hierarchy. Other SDK errors may need additional mapping.

``` python
from litellm import acompletion

response = await acompletion(
    model="ollama_chat/qwen2.5:3b",
    api_base="http://localhost:11434",
    messages=[{"role": "user", "content": "Explain LLM tool calling in two sentences."}],
    temperature=0.0,
    max_tokens=150,
)
```

  --------------------------------------------------------------------------------------------
  Internal concept        Native Ollama                LiteLLM
  ----------------------- ---------------------------- ---------------------------------------
  Model identifier        `qwen2.5:3b`                 `ollama_chat/qwen2.5:3b`

  Output token limit      `num_predict`                `max_tokens`

  Text                    `response.message.content`   `response.choices[0].message.content`

  Input tokens            `prompt_eval_count`          `usage.prompt_tokens`

  Output tokens           `eval_count`                 `usage.completion_tokens`

  Finish reason           `done_reason`                `choices[0].finish_reason`

  Structured output       `format`                     `response_format`
  --------------------------------------------------------------------------------------------

The adapter explicitly rejects tool calls, tool conversation history and `top_k` rather than silently dropping unsupported features. It sets `num_retries=0` to keep retry policy explicit for the next lesson; this is not proof that all underlying transports never retry.

``` python
provider = LiteLLMProvider(api_base="http://localhost:11434")
gateway = LLMGateway(provider)
```

Run the experiments from the repository root:

``` powershell
uv run python -m experiments.litellm_experiment
uv run python -m experiments.provider_comparison
uv run python -m experiments.litellm_invoice_experiment
```

## 4. Structured outputs

Generate the schema from `InvoiceExtraction.model_json_schema()` and pass it in `LLMRequest.response_schema`. The LiteLLM adapter translates it into:

``` python
response_format = None
if request.response_schema is not None:
    response_format = {
        "type": "json_schema",
        "json_schema": {
            "name": "structured_response",
            "schema": request.response_schema,
            "strict": True,
        },
    }
```

Pass `response_format=response_format` to `acompletion()`. Actual enforcement depends on provider and SDK capabilities. The invoice service still uses `InvoiceExtraction.model_validate_json` and deterministic business validation. Schema validity does not establish factual accuracy or resistance to prompt injection.

## 5. Actual experiment results

Initial LiteLLM connectivity experiment: 39 input tokens, 49 output tokens, 88 total tokens, 20,286.51 ms latency.

  Metric             Native Ollama     LiteLLM
  ---------------- --------------- -----------
  Input tokens                  43          43
  Output tokens                 47          47
  Total tokens                  90          90
  Latency (ms)             8150.40    11676.76
  Finish reason               stop        stop
  Tool calls                     0           0
  Generated text         Identical   Identical

Observed difference: 3526.36 ms (43.27% relative to native Ollama). One sequential execution per adapter cannot isolate SDK overhead; warm-up, caching and runtime variability are confounders. The generated explanation also describes training too narrowly as fine-tuning; training includes pretraining and other parameter optimization.

The structured invoice experiment was reported complete by the learner. Its actual output was not supplied, so field accuracy and strict schema enforcement are not independently verified. Ruff and mypy completion was acknowledged, but detailed logs were not supplied.

## 6. Recovery incident

The comparison initially failed with `AttributeError: 'LLMRequest' object has no attribute 'tools'`. Missing branch changes were suspected but not proven. A Codex recovery prompt was provided to inspect Git history, restore tool schemas and native Ollama integration, preserve existing work and test without destructive operations. The later successful comparison confirms the immediate blocker is resolved, not that every tool calling feature was recovered.

## 7. Interview questions and answers

**Q1. Why use LiteLLM?**\
It reduces provider-specific integration code through a unified API. Model behavior and capability differences still require evaluation.

**Q2. Why retain a custom gateway?**\
LiteLLM handles provider interoperability; our gateway owns application contracts and policies. This isolates business logic from external SDK details.

**Q3. SDK versus Proxy?**\
The SDK runs inside the application. The Proxy is a separate network service that can centralize access, routing and governance for multiple clients.

**Q4. How would you migrate from Ollama to OpenAI?**\
Configure credentials and a supported model identifier, select the adapter, verify capabilities, and evaluate quality, latency and cost. Preserve business contracts; do not assume model equivalence.

**Q5. Does LiteLLM add latency?**\
Potentially, but our observed 3.53-second difference is not a causal overhead measurement. Repeated controlled measurements would be needed.

**Q6. Does structured output guarantee correct extraction?**\
No. It constrains representation where supported. Pydantic checks the application schema, deterministic rules check business consistency, and source verification is needed for factual accuracy.

**Q7. Why normalize exceptions?**\
Callers can handle stable application-level error categories without depending on every vendor's exception classes. This also supports centralized retry and fallback policy.

**Q8. Why reject unsupported parameters?**\
Silently dropping a required capability can violate application guarantees. Explicit rejection makes incompatibility visible and testable.

## 8. Completion and deferred scope

Learning objective completed at prototype scope. Deferred: LiteLLM tool calling parity, live second-vendor verification, Proxy deployment, comprehensive regression tests and FastAPI provider selection. No production readiness claim.

Next lesson: **LLM-015 --- Reliability and Resilience** (timeouts, retryable errors, exponential backoff, jitter, fallback and retry amplification). Keep implementation small and manual, with one simulated failure experiment.
