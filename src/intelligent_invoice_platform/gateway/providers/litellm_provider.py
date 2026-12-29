from time import perf_counter

from litellm import (
    acompletion,
    APIConnectionError,
    Timeout,
    NotFoundError,
    APIError,
)

from intelligent_invoice_platform.gateway.exceptions import (
    InvalidProviderResponseError,
    ModelNotFoundError,
    ProviderConnectionError,
    ProviderError,
    ProviderTimeoutError,
)
from intelligent_invoice_platform.gateway.providers.base import (
    BaseLLMProvider,
)
from intelligent_invoice_platform.gateway.schemas import (
    LLMRequest,
    LLMResponse,
    TokenUsage,
)


class LiteLLMProvider(BaseLLMProvider):

    def __init__(
        self,
        api_base: str | None = None,
    ) -> None:
        self._api_base = api_base

    @property
    def name(self) -> str:
        return "litellm"

    async def generate(
        self,
        request: LLMRequest,
    ) -> LLMResponse:

        config = request.generation_config

        # Explicitly reject features not implemented yet.
        if request.tools:
            raise ProviderError(
                "Tool calling is not supported by this adapter yet"
            )

        # if request.response_schema is not None:
        #     raise ProviderError(
        #         "Structured output is not supported yet"
        #     )

        if config.top_k is not None:
            raise ProviderError(
                "top_k is not supported by this adapter"
            )

        if any(
            message.role == "tool" or message.tool_calls
            for message in request.messages
        ):
            raise ProviderError(
                "Tool conversation history is not supported yet"
            )

        messages = [
            {
                "role": message.role,
                "content": message.content,
            }
            for message in request.messages
        ]
        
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

        start = perf_counter()

        try:
            response = await acompletion(
                model=request.model,
                messages=messages,
                api_base=self._api_base,
                temperature=config.temperature,
                top_p=config.top_p,
                max_tokens=config.max_output_tokens,
                response_format=response_format,
                stream=False,
                num_retries=0,
            )

        except Timeout as exc:
            raise ProviderTimeoutError(
                "LiteLLM request timed out"
            ) from exc

        except NotFoundError as exc:
            raise ModelNotFoundError(
                f"Model unavailable: {request.model}"
            ) from exc

        except APIConnectionError as exc:
            raise ProviderConnectionError(
                "Unable to connect to the model provider"
            ) from exc

        except APIError as exc:
            raise ProviderError(
                "LiteLLM generation failed"
            ) from exc

        latency_ms = (perf_counter() - start) * 1000

        if not response.choices:
            raise InvalidProviderResponseError(
                "Provider returned no completion choices"
            )

        choice = response.choices[0]
        content = choice.message.content

        if choice.message.tool_calls:
            raise InvalidProviderResponseError(
                "Unexpected tool calls in provider response"
            )

        if content is None:
            raise InvalidProviderResponseError(
                "Provider returned no message content"
            )

        usage = getattr(response, "usage", None)

        token_usage = TokenUsage(
            input_tokens=(
                usage.prompt_tokens if usage else None
            ),
            output_tokens=(
                usage.completion_tokens if usage else None
            ),
            total_tokens=(
                usage.total_tokens if usage else None
            ),
        )

        return LLMResponse(
            content=content,
            model=response.model or request.model,
            provider=self.name,
            usage=token_usage,
            latency_ms=latency_ms,
            finish_reason=choice.finish_reason,
        )