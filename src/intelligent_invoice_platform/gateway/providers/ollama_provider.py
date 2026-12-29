from time import perf_counter

import httpx
from ollama import AsyncClient, ResponseError
from ollama import Message as NativeMessage
from pydantic import ValidationError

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
    Message,
    TokenUsage,
    ToolCall,
)


class OllamaProvider(BaseLLMProvider):
    """Provider implementation for locally hosted Ollama models."""

    def __init__(
        self, host: str = "http://localhost:11434", timeout: float = 120.0
    ) -> None:
        self._client = AsyncClient(host=host, timeout=timeout)

    @property
    def name(self) -> str:
        return "ollama"

    @staticmethod
    def _to_ollama_message(message: Message) -> NativeMessage:
        native = NativeMessage(role=message.role, content=message.content)
        # SDK 0.6.5 correlates results by tool_name and has no call ID fields.
        if message.role == "tool":
            native.tool_name = message.tool_name
        elif message.tool_calls:
            native.tool_calls = [
                NativeMessage.ToolCall(
                    function=NativeMessage.ToolCall.Function(
                        name=call.name, arguments=call.arguments
                    )
                )
                for call in message.tool_calls
            ]
        return native

    async def generate(self, request: LLMRequest) -> LLMResponse:
        if request.tools and request.response_schema is not None:
            raise ProviderError(
                "Ollama gateway does not combine tools and structured output"
            )

        messages = [self._to_ollama_message(message) for message in request.messages]
        config = request.generation_config

        options = {
            "temperature": config.temperature,
            "top_p": config.top_p,
            "num_predict": config.max_output_tokens,
        }

        if config.top_k is not None:
            options["top_k"] = config.top_k

        start = perf_counter()
        try:
            response = await self._client.chat(
                model=request.model,
                messages=messages,
                options=options,
                stream=False,
                tools=request.tools,
                format=request.response_schema,
            )

        except ValidationError as exc:
            raise InvalidProviderResponseError("Invalid Ollama chat response") from exc
        except ResponseError as exc:
            if exc.status_code == 404:
                raise ModelNotFoundError(f"Model '{request.model}' not found") from exc

            raise ProviderError(
                f"Ollama request failed with status code {exc.status_code}"
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError("Ollama request timed out") from exc

        except (ConnectionError, httpx.NetworkError) as exc:
            raise ProviderConnectionError(
                "Could not communicate with the Ollama server"
            ) from exc

        end = perf_counter()
        latency_ms = (end - start) * 1000

        try:
            calls = [
                ToolCall(
                    name=call.function.name,
                    arguments=dict(call.function.arguments),
                    id=getattr(call, "id", None),
                )
                for call in response.message.tool_calls or ()
            ]
            content = response.message.content
            if content is None and not calls:
                raise InvalidProviderResponseError("Ollama returned no message content")

            input_tokens = response.prompt_eval_count
            output_tokens = response.eval_count
            total_tokens = None
            if input_tokens is not None and output_tokens is not None:
                total_tokens = input_tokens + output_tokens

            return LLMResponse(
                content=content if content is not None else "",
                model=response.model or request.model,
                provider=self.name,
                usage=TokenUsage(
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    total_tokens=total_tokens,
                ),
                latency_ms=latency_ms,
                finish_reason=response.done_reason,
                tool_calls=calls,
            )
        except (AttributeError, TypeError, ValueError) as exc:
            raise InvalidProviderResponseError("Invalid Ollama chat response") from exc
