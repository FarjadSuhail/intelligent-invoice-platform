from intelligent_invoice_platform.context_budget import (
    fits_context_window,
)
from intelligent_invoice_platform.gateway.exceptions import (
    ContextBudgetExceededError,
)
from intelligent_invoice_platform.gateway.providers.base import (
    BaseLLMProvider,
)
from intelligent_invoice_platform.gateway.schemas import (
    LLMRequest,
    LLMResponse,
)


class LLMGateway:
    """Central service for coordinating LLM inference."""

    def __init__(self, provider: BaseLLMProvider) -> None:
        self._provider = provider

    def validate_context_budget(
        self,
        request: LLMRequest,
        input_tokens: int,
        context_window: int,
        safety_margin: int = 200,
    ) -> None:
        reserved_output = (
            request.generation_config.max_output_tokens
        )

        if not fits_context_window(
            input_tokens=input_tokens,
            reserved_output_tokens=reserved_output,
            context_window=context_window,
            safety_margin=safety_margin,
        ):
            required = (
                input_tokens + reserved_output + safety_margin
            )

            raise ContextBudgetExceededError(
                f"Request requires {required} tokens, "
                f"but context window is {context_window} tokens"
            )

    async def generate(self, request: LLMRequest) -> LLMResponse:
        return await self._provider.generate(request)