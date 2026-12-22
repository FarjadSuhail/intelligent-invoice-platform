import asyncio
from statistics import mean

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
    gateway = LLMGateway(OllamaProvider())

    request = LLMRequest(
        model="qwen2.5:3b",
        messages=[
            Message(
                role="user",
                content=(
                    "Extract the invoice number, supplier, "
                    "total amount and currency. Return only JSON.\n"
                    "Rechnungsnummer: RE-2026-042\n"
                    "Lieferant: Muster GmbH\n"
                    "Gesamtbetrag: 1190 EUR"
                ),
            )
        ],
        generation_config=GenerationConfig(
            temperature=0.0,
            max_output_tokens=200,
        ),
    )

    latencies: list[float] = []

    for run in range(5):
        response = await gateway.generate(request)
        latencies.append(response.latency_ms)

        print(f"\nRun {run + 1}")
        print(f"Latency: {response.latency_ms:.2f} ms")
        print(f"Token usage: {response.usage.model_dump()}")
        print(f"Response: {response.content}")

    print("\n--- Benchmark Summary ---")
    print(f"Average latency: {mean(latencies):.2f} ms")
    print(f"Minimum latency: {min(latencies):.2f} ms")
    print(f"Maximum latency: {max(latencies):.2f} ms")
    print(f"First request: {latencies[0]:.2f} ms")
    print(f"Warm average: {mean(latencies[1:]):.2f} ms")


if __name__ == "__main__":
    asyncio.run(main())