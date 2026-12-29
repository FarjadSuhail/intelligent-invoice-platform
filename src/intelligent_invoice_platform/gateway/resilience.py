import asyncio
import logging
import random

from pydantic import BaseModel, ConfigDict, Field

from intelligent_invoice_platform.gateway.exceptions import (
    ModelNotFoundError,
    ProviderConnectionError,
    ProviderTimeoutError,
)
from intelligent_invoice_platform.gateway.schemas import (
    LLMRequest,
    LLMResponse,
)
from intelligent_invoice_platform.gateway.service import LLMGateway

logger = logging.getLogger(__name__)


class RetryConfig(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
    )

    max_attempts: int = Field(default=3, ge=1, le=10)

    attempt_timeout_seconds: float = Field(
        default=60.0,
        gt=0,
    )

    overall_timeout_seconds: float = Field(
        default=180.0,
        gt=0,
    )

    base_delay_seconds: float = Field(
        default=1.0,
        ge=0,
    )

    max_delay_seconds: float = Field(
        default=10.0,
        ge=0,
    )

    jitter: bool = True


RETRYABLE_EXCEPTIONS = (
    ProviderConnectionError,
    ProviderTimeoutError,
)

FALLBACK_EXCEPTIONS = (
    ProviderConnectionError,
    ProviderTimeoutError,
    ModelNotFoundError,
)


class ResilientLLMGateway:

    def __init__(
        self,
        gateway: LLMGateway,
        config: RetryConfig | None = None,
        fallback_gateway: LLMGateway | None = None,
        fallback_model: str | None = None,
    ) -> None:
        if (fallback_gateway is None) != (fallback_model is None):
            raise ValueError(
                "Fallback gateway and model must "
                "be configured together"
            )

        if fallback_model is not None and not fallback_model.strip():
            raise ValueError("Fallback model must not be blank")

        self._gateway = gateway
        self._config = config or RetryConfig()
        self._fallback_gateway = fallback_gateway
        self._fallback_model = fallback_model

    def _calculate_delay(
        self,
        failed_attempt: int,
    ) -> float:
        delay = min(
            self._config.max_delay_seconds,
            self._config.base_delay_seconds
            * 2 ** (failed_attempt - 1),
        )

        if self._config.jitter:
            return random.uniform(0.0, delay)

        return delay

    async def _generate_once(
        self,
        gateway: LLMGateway,
        request: LLMRequest,
    ) -> LLMResponse:
        try:
            async with asyncio.timeout(
                self._config.attempt_timeout_seconds
            ):
                return await gateway.generate(request)

        except TimeoutError as exc:
            raise ProviderTimeoutError(
                "LLM attempt exceeded its timeout"
            ) from exc

    async def _generate_with_retries(
        self,
        request: LLMRequest,
    ) -> LLMResponse:
        for attempt in range(
            1,
            self._config.max_attempts + 1,
        ):
            try:
                return await self._generate_once(
                    self._gateway,
                    request,
                )

            except RETRYABLE_EXCEPTIONS as exc:
                if attempt == self._config.max_attempts:
                    raise

                delay = self._calculate_delay(attempt)

                logger.warning(
                    "LLM attempt %d/%d failed with %s. "
                    "Retrying in %.2f seconds.",
                    attempt,
                    self._config.max_attempts,
                    type(exc).__name__,
                    delay,
                )

                await asyncio.sleep(delay)

        raise RuntimeError("Unexpected retry loop termination")

    async def generate(
        self,
        request: LLMRequest,
    ) -> LLMResponse:
        try:
            async with asyncio.timeout(
                self._config.overall_timeout_seconds
            ):
                return await self._generate_with_fallback(
                    request
                )

        except TimeoutError as exc:
            raise ProviderTimeoutError(
                "LLM request exceeded its overall deadline"
            ) from exc

    async def _generate_with_fallback(
        self,
        request: LLMRequest,
    ) -> LLMResponse:
        try:
            return await self._generate_with_retries(request)

        except FALLBACK_EXCEPTIONS as exc:
            if (
                self._fallback_gateway is None
                or self._fallback_model is None
            ):
                raise

            logger.warning(
                "Primary model %s failed with %s. "
                "Switching to fallback model %s.",
                request.model,
                type(exc).__name__,
                self._fallback_model,
            )

            fallback_request = request.model_copy(
                update={
                    "model": self._fallback_model,
                }
            )

            return await self._generate_once(
                self._fallback_gateway,
                fallback_request,
            )