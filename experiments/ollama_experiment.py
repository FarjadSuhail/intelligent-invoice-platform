import asyncio

from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.schemas import (
    GenerationConfig,
    LLMRequest,
    Message,
)

from intelligent_invoice_platform.gateway.service import LLMGateway

async def main() -> None:
    provider = OllamaProvider()
    gateway = LLMGateway(provider)
    
    request = LLMRequest(
        model="qwen2.5:3b",
        messages=[
            Message(
                role="user",
                content="Explain what an invoice is in one sentence.",
            )
        ],
        generation_config=GenerationConfig(
            temperature=0.0,
            max_output_tokens=100,
        ),
    )

    # await provider.generate(request)
    # response = await provider.generate(request)
    response = await gateway.generate(request)
    print(response.model_dump_json(indent=4))


if __name__ == "__main__":
    asyncio.run(main())