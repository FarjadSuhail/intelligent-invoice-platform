from ollama import AsyncClient, ResponseError
from time import perf_counter

import httpx

from intelligent_invoice_platform.gateway.exceptions import (
    InvalidProviderResponseError,
    ModelNotFoundError,
    ProviderConnectionError,
    ProviderError,
    ProviderTimeoutError,
)

from intelligent_invoice_platform.gateway.exceptions import (
    ModelNotFoundError,
    ProviderError,
)

from intelligent_invoice_platform.gateway.providers.base import (
    BaseLLMProvider,
)
from intelligent_invoice_platform.gateway.schemas import (
    LLMRequest,
    LLMResponse,
    TokenUsage
)


class OllamaProvider(BaseLLMProvider):
    """Provider implementation for locally hosted Ollama models."""

    def __init__(
        self,
        host: str = "http://localhost:11434",
        timeout: float = 120.0
    ) -> None:
        self._client = AsyncClient(host=host, timeout=timeout)

    @property
    def name(self) -> str:
        return "ollama"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        

        messages = [
            message.model_dump()
            for message in request.messages
        ]

        config = request.generation_config

        # TODO: Construct the Ollama options dictionary.
        options = {
            "temperature": config.temperature,
            "top_p": config.top_p,
            "num_predict": config.max_output_tokens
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
                format=request.response_schema,
            )
        
        except ResponseError as exc:
            if exc.status_code == 404:
                raise ModelNotFoundError(
                    f"Model '{request.model}' not found"
                ) from exc

            raise ProviderError(
                f"Ollama request failed with status code {exc.status_code}"
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderTimeoutError(
                "Ollama request timed out"
            ) from exc

        except (ConnectionError, httpx.NetworkError) as exc:
            raise ProviderConnectionError(
                "Could not communicate with the Ollama server"
            ) from exc   
            
        end = perf_counter()
        latency_ms = (end - start) * 1000
        # print(response)
        
        input_tokens = response.prompt_eval_count
        output_tokens = response.eval_count
        
        total_tokens = None
        
        if input_tokens is not None and output_tokens is not None:
            total_tokens = input_tokens + output_tokens
            
        usage = TokenUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )
        
        if response.message.content is None:
            raise InvalidProviderResponseError("Ollama returned no message content")
        
        return LLMResponse(
            content=response.message.content,
            model=response.model,
            provider=self.name,
            usage=usage,
            latency_ms=latency_ms,
            finish_reason=response.done_reason
        )
        
