# LLM-006 --- Provider Abstraction and LLM Gateway

Week 6 \| Phase 2 \| Intelligent Invoice Processing Platform

## 1. Business objective

Build a reusable Python gateway so invoice extraction does not depend on a particular model SDK. Start with local Ollama and Qwen 2.5 3B; add another provider in Week 8. The gateway is not yet a production-ready multi-provider service.

## 2. Architecture and requirements

``` text
Invoice processing engine (Week 7)
  -> LLMGateway
    -> BaseLLMProvider
      -> OllamaProvider -> AsyncClient -> Ollama -> Qwen
```

BR-GW-01 common provider interface; 02 standardized request; 03 standardized response; 04 configurable generation; 05 reject unsupported parameters; 06 context budget; 07 usage and latency; 08 consistent exceptions; 09 tests without a live model. Unsupported-parameter enforcement across providers and automatic context checks remain pending.

-   Adapter: translates internal contracts to SDK requests and SDK responses back to internal contracts.
-   Dependency inversion: gateway depends on an abstract provider rather than Ollama.
-   Dependency injection: provider passed through constructor.
-   Composition: gateway owns a reference to a provider; inheritance implements the provider contract.
-   Polymorphism: different providers can implement the same generate method.
-   Separation of concerns: invoice business logic, gateway policy, and provider transport stay separate.

## 3. Repository layout

``` text
src/intelligent_invoice_platform/
  schemas.py
  token_analyzer.py
  context_budget.py
  gateway/
    __init__.py
    schemas.py
    exceptions.py
    service.py
    providers/
      __init__.py
      base.py
      ollama_provider.py
experiments/
  ollama_experiment.py
  inference_benchmark.py
tests/
  test_gateway_schemas.py
  test_ollama_provider.py  # planned; automated tests deferred
```

Branch: `feature/llm-006-provider-abstraction` (learner reported). Setup: `uv add ollama httpx`; `ollama pull qwen2.5:3b`. SDK and local inference verified by learner output. Final Git status not inspected.

## 4. Standardized Pydantic contracts

  ----------------------------------------------------------------------------------------------------------------------------------------------------------------
  Model                               Fields and constraints
  ----------------------------------- ----------------------------------------------------------------------------------------------------------------------------
  Message                             role: system/user/assistant; content: nonblank string, preserve whitespace

  GenerationConfig                    temperature 0--2 default 0; top_p \>0 and \<=1 default 1; optional top_k \>=1; max_output_tokens \>0 default 1000

  TokenUsage                          optional nonnegative input/output/total counts; validate sum when all three available

  LLMRequest                          nonblank model; at least one Message; independent default GenerationConfig

  LLMResponse                         content string (empty allowed); nonblank model/provider; TokenUsage; finite nonnegative latency_ms; optional finish_reason
  ----------------------------------------------------------------------------------------------------------------------------------------------------------------

Use strict Pydantic validation, field validators for nonblank strings, model validators for cross-field rules, and default_factory for nested defaults. Type hints aid static checking; Pydantic validates runtime data. Strict mode does not imply immutability or forbid extra fields. None means unknown, not zero. The schema does not invent missing usage values; the adapter may derive total from two reported counts.

## 5. Abstract provider

``` python
from abc import ABC, abstractmethod
from intelligent_invoice_platform.gateway.schemas import LLMRequest, LLMResponse

class BaseLLMProvider(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        ...
```

An incomplete subclass cannot be instantiated. An override containing pass can satisfy ABC mechanically but still be incorrect; use static checks and tests. Async enables nonblocking network waits, not guaranteed parallel model execution.

## 6. Ollama adapter

The following is a consolidated reference implementation of the taught successful path and error handlers, not a copy independently verified against the repository. Typed Ollama Options/Message objects are used here to avoid loose dictionary inference; verify against the installed SDK and mypy.

``` python
from time import perf_counter
import httpx
from ollama import AsyncClient, Message as OllamaMessage, Options, ResponseError
from intelligent_invoice_platform.gateway.providers.base import BaseLLMProvider
from intelligent_invoice_platform.gateway.schemas import LLMRequest, LLMResponse, TokenUsage
from intelligent_invoice_platform.gateway.exceptions import (
    ModelNotFoundError, ProviderError, ProviderConnectionError,
    ProviderTimeoutError, InvalidProviderResponseError,
)

class OllamaProvider(BaseLLMProvider):
    def __init__(self, host: str = "http://localhost:11434", timeout: float = 120.0) -> None:
        self._client = AsyncClient(host=host, timeout=timeout)

    @property
    def name(self) -> str:
        return "ollama"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        messages = [OllamaMessage(role=m.role, content=m.content) for m in request.messages]
        config = request.generation_config
        options = Options(temperature=config.temperature, top_p=config.top_p,
                          num_predict=config.max_output_tokens, top_k=config.top_k)
        start = perf_counter()
        try:
            response = await self._client.chat(model=request.model, messages=messages,
                                               options=options, stream=False)
        except ResponseError as exc:
            if exc.status_code == 404:
                raise ModelNotFoundError(f"Model '{request.model}' not found") from exc
            raise ProviderError(f"Ollama request failed with status code {exc.status_code}") from exc
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("Ollama request timed out") from exc
        except (ConnectionError, httpx.NetworkError) as exc:
            raise ProviderConnectionError("Could not communicate with the Ollama server") from exc
        latency_ms = (perf_counter() - start) * 1000
        input_tokens = response.prompt_eval_count
        output_tokens = response.eval_count
        total_tokens = None
        if input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens
        usage = TokenUsage(input_tokens=input_tokens, output_tokens=output_tokens,
                           total_tokens=total_tokens)
        if response.message.content is None:
            raise InvalidProviderResponseError("Ollama returned no message content")
        return LLMResponse(content=response.message.content, model=response.model,
                           provider=self.name, usage=usage, latency_ms=latency_ms,
                           finish_reason=response.done_reason)
```

The lesson used `message.model_dump()` and an options dictionary with conditional insertion of top_k. With typed Options above, verify that the installed SDK omits None fields during serialization. Never silently override requested parameters. Reuse a client per provider instance for connection pooling; manage cleanup through application lifespan later. HTTPX timeout is not a strict overall deadline. `perf_counter` measures elapsed seconds; multiply by 1000 for milliseconds. Client-observed latency includes network/server wait and inference, not just generation.

## 7. Exceptions and failure handling

``` python
class LLMGatewayError(Exception):
    pass
class ProviderError(LLMGatewayError):
    pass
class ModelNotFoundError(ProviderError):
    pass
class ProviderConnectionError(ProviderError):
    pass
class ProviderTimeoutError(ProviderError):
    pass
class InvalidProviderResponseError(ProviderError):
    pass
class ContextBudgetExceededError(LLMGatewayError):
    pass
```

`raise CustomError(...) from exc` preserves the original cause. Compare status codes with ==, use is None for missing values. A raise exits the normal path, so else is unnecessary after a conditional raise. For this endpoint we map 404 to missing model; refine if other 404 causes arise. Do not expose raw exception chains or sensitive prompts to end users. Missing content is not the same as empty content. Other malformed response/schema errors are not yet comprehensively normalized.

Manual evidence: successful inference returned 39 input + 33 output = 72 tokens, 4962.0381 ms; invalid model produced 404 translated to ModelNotFoundError; unused port 11435 produced ProviderConnectionError; timeout 0.001 s produced ProviderTimeoutError. Other HTTP errors and missing content remain unverified.

## 8. Gateway and context policy

``` python
from intelligent_invoice_platform.context_budget import fits_context_window
from intelligent_invoice_platform.gateway.exceptions import ContextBudgetExceededError
from intelligent_invoice_platform.gateway.providers.base import BaseLLMProvider
from intelligent_invoice_platform.gateway.schemas import LLMRequest, LLMResponse

class LLMGateway:
    def __init__(self, provider: BaseLLMProvider) -> None:
        self._provider = provider

    def validate_context_budget(self, request: LLMRequest, input_tokens: int,
                                context_window: int, safety_margin: int = 200) -> None:
        reserved = request.generation_config.max_output_tokens
        if not fits_context_window(input_tokens, reserved, context_window, safety_margin):
            required = input_tokens + reserved + safety_margin
            raise ContextBudgetExceededError(
                f"Request requires {required} tokens, but context window is {context_window} tokens")

    async def generate(self, request: LLMRequest) -> LLMResponse:
        return await self._provider.generate(request)
```

Budget utility validates nonnegative input/output/margin and positive context capacity, then checks input + reserved output + margin \<= capacity. Example 400 + 2800 + 1000 + 200 = 4400 exceeds 4096 by 304. Learner chose explicit rejection over silent truncation or reducing output. Margin 200 is a development heuristic. The validator is callable but not automatically invoked by generate. Qwen requires compatible tokenization including chat framing and effective configured context size; tiktoken OpenAI counts are not exact for Qwen. Provider-reported usage is available after inference, not a preflight guarantee.

## 9. Testing and delivery checkpoint

Manual experiments are not automated regression tests. Use pytest-asyncio and AsyncMock for SDK chat; verify awaited arguments, optional top_k, response mapping, unknown/zero counts, all exception branches. Fake provider tests should verify gateway delegation and context boundaries without network. Learner requested deferring detailed provider tests. Final quality checks: `uv run ruff format src tests experiments`, `uv run ruff check src tests experiments`, `uv run mypy src`, `uv run pytest -v`. CI, final test results, client cleanup, strict deadline, automatic context enforcement, provider capability checks and Git push remain pending/unverified. No production readiness claim.

## 10. Week 7 bridge

Benchmark returned correct invoice values but Markdown fences, camelCase keys and string amount. Next: prompt design, structured outputs, invoice-specific schemas, PDF processing, deterministic Decimal-based monetary validation, human review, prompt injection defenses, labeled synthetic evaluation and FastAPI integration. Week 8: second provider, routing, reliability, streaming, budget enforcement, UI and deployment where feasible. Qwen 2.5 3B license should be reviewed before commercial deployment.
