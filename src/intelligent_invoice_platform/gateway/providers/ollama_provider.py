from ollama import AsyncClient
from time import perf_counter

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
    ) -> None:
        self._client = AsyncClient(host=host)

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
        
        response = await self._client.chat(
            model = request.model,
            messages = messages,
            options = options,
            stream = False
        )
        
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
            raise ValueError("Ollama returned no message content")
        
        return LLMResponse(
            content=response.message.content,
            model=response.model,
            provider=self.name,
            usage=usage,
            latency_ms=latency_ms,
            finish_reason=response.done_reason
        )
        
