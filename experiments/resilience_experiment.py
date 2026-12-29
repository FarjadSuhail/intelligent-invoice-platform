import asyncio
import logging
from time import perf_counter

from intelligent_invoice_platform.gateway.exceptions import (
    ModelNotFoundError,
    ProviderConnectionError,
    ProviderError,
    ProviderTimeoutError,
)
from intelligent_invoice_platform.gateway.providers.base import (
    BaseLLMProvider,
)
from intelligent_invoice_platform.gateway.resilience import (
    ResilientLLMGateway,
    RetryConfig,
)
from intelligent_invoice_platform.gateway.schemas import (
    LLMRequest,
    LLMResponse,
    Message,
)
from intelligent_invoice_platform.gateway.service import LLMGateway


class SimulatedProvider(BaseLLMProvider):

    def __init__(
        self,
        provider_name: str,
        failures: list[Exception] | None = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self._name = provider_name
        self._failures = list(failures or [])
        self._delay_seconds = delay_seconds
        self.attempts = 0

    @property
    def name(self) -> str:
        return self._name

    async def generate(
        self,
        request: LLMRequest,
    ) -> LLMResponse:

        self.attempts += 1
        start = perf_counter()

        await asyncio.sleep(self._delay_seconds)

        if self._failures:
            raise self._failures.pop(0)

        return LLMResponse(
            content="Simulated successful response",
            model=request.model,
            provider=self.name,
            latency_ms=(perf_counter() - start) * 1000,
            finish_reason="stop",
        )


REQUEST = LLMRequest(
    model="primary-model",
    messages=[
        Message(
            role="user",
            content="Explain LLM resilience.",
        )
    ],
)

CONFIG = RetryConfig(
    max_attempts=3,
    attempt_timeout_seconds=0.5,
    overall_timeout_seconds=3.0,
    base_delay_seconds=0.1,
    max_delay_seconds=0.5,
    jitter=False,
)


async def run_case(
    title: str,
    primary: SimulatedProvider,
    fallback: SimulatedProvider | None = None,
    config: RetryConfig = CONFIG,
    expected_primary_attempts: int = 1,
    expected_fallback_attempts: int = 0,
    expected_provider: str | None = None,
    expected_error: type[Exception] | None = None,
) -> None:

    print(f"\n--- {title} ---")

    gateway = ResilientLLMGateway(
        gateway=LLMGateway(primary),
        config=config,
        fallback_gateway=(
            LLMGateway(fallback)
            if fallback is not None
            else None
        ),
        fallback_model=(
            "fallback-model"
            if fallback is not None
            else None
        ),
    )

    start = perf_counter()

    try:
        response = await gateway.generate(REQUEST)

    except Exception as exc:
        print("Error:", type(exc).__name__)
        print("Message:", str(exc))

        assert expected_error is not None, (
            f"Unexpected error: {exc}"
        )

        assert type(exc) is expected_error

    else:
        print("Provider:", response.provider)
        print("Model:", response.model)
        print("Content:", response.content)

        assert expected_error is None
        assert response.provider == expected_provider

        expected_model = (
            "fallback-model"
            if expected_fallback_attempts
            else REQUEST.model
        )

        assert response.model == expected_model

    elapsed_ms = (perf_counter() - start) * 1000

    fallback_attempts = (
        fallback.attempts
        if fallback is not None
        else 0
    )

    print("Primary attempts:", primary.attempts)
    print("Fallback attempts:", fallback_attempts)
    print(f"Total elapsed: {elapsed_ms:.2f} ms")

    assert primary.attempts == expected_primary_attempts
    assert fallback_attempts == expected_fallback_attempts

    assert REQUEST.model == "primary-model"

    print("Result: PASS")


async def main() -> None:

    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s: %(message)s",
    )

    # TC-001: Immediate success
    await run_case(
        title="TC-001: Immediate success",
        primary=SimulatedProvider("primary"),
        expected_provider="primary",
    )

    # TC-002: Temporary failure, then success
    await run_case(
        title="TC-002: Retry and recover",
        primary=SimulatedProvider(
            "primary",
            failures=[
                ProviderConnectionError(
                    "Temporary connection failure"
                ),
            ],
        ),
        expected_primary_attempts=2,
        expected_provider="primary",
    )

    # TC-003: Exhaust retries, then fallback
    await run_case(
        title="TC-003: Fallback after retries",
        primary=SimulatedProvider(
            "primary",
            failures=[
                ProviderConnectionError("Failure 1"),
                ProviderConnectionError("Failure 2"),
                ProviderConnectionError("Failure 3"),
            ],
        ),
        fallback=SimulatedProvider("fallback"),
        expected_primary_attempts=3,
        expected_fallback_attempts=1,
        expected_provider="fallback",
    )

    # TC-004: Model unavailable
    await run_case(
        title="TC-004: Model not found",
        primary=SimulatedProvider(
            "primary",
            failures=[
                ModelNotFoundError(
                    "Primary model unavailable"
                ),
            ],
        ),
        fallback=SimulatedProvider("fallback"),
        expected_primary_attempts=1,
        expected_fallback_attempts=1,
        expected_provider="fallback",
    )

    # TC-005: Non-retryable error
    await run_case(
        title="TC-005: Permanent failure",
        primary=SimulatedProvider(
            "primary",
            failures=[
                ProviderError("Invalid request"),
            ],
        ),
        fallback=SimulatedProvider("fallback"),
        expected_primary_attempts=1,
        expected_fallback_attempts=0,
        expected_error=ProviderError,
    )

    # TC-006: Overall deadline expires
    await run_case(
        title="TC-006: Overall deadline",
        primary=SimulatedProvider(
            "primary",
            delay_seconds=5.0,
        ),
        fallback=SimulatedProvider("fallback"),
        config=RetryConfig(
            max_attempts=3,
            attempt_timeout_seconds=0.5,
            overall_timeout_seconds=0.2,
            base_delay_seconds=0.1,
            jitter=False,
        ),
        expected_primary_attempts=1,
        expected_fallback_attempts=0,
        expected_error=ProviderTimeoutError,
    )

    print("\nAll six experiments passed.")


if __name__ == "__main__":
    asyncio.run(main())