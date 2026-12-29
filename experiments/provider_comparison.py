import asyncio

from intelligent_invoice_platform.gateway.providers.base import (
    BaseLLMProvider,
)
from intelligent_invoice_platform.gateway.providers.litellm_provider import (
    LiteLLMProvider,
)
from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.schemas import (
    GenerationConfig,
    LLMRequest,
    Message,
)
from intelligent_invoice_platform.gateway.service import LLMGateway


async def run_experiment(
    provider: BaseLLMProvider,
    model: str,
) -> None:

    gateway = LLMGateway(provider)

    request = LLMRequest(
        model=model,
        messages=[
            Message(
                role="user",
                content=(
                    "Explain the difference between "
                    "LLM inference and training in two sentences."
                ),
            )
        ],
        generation_config=GenerationConfig(
            temperature=0.0,
            max_output_tokens=150,
        ),
    )

    response = await gateway.generate(request)

    print(response.model_dump_json(indent=4))


async def main() -> None:

    print("\n--- Native Ollama Provider ---\n")

    await run_experiment(
        provider=OllamaProvider(),
        model="qwen2.5:3b",
    )

    print("\n--- LiteLLM Provider ---\n")

    await run_experiment(
        provider=LiteLLMProvider(
            api_base="http://localhost:11434",
        ),
        model="ollama_chat/qwen2.5:3b",
    )


if __name__ == "__main__":
    asyncio.run(main())