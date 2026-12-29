import asyncio
from time import perf_counter

from litellm import acompletion


async def main() -> None:
    start = perf_counter()

    response = await acompletion(
        model="ollama_chat/qwen2.5:3b",
        api_base="http://localhost:11434",
        messages=[
            {
                "role": "user",
                "content": "Explain LLM tool calling in two sentences.",
            }
        ],
        temperature=0.0,
        max_tokens=150,
    )

    latency_ms = (perf_counter() - start) * 1000

    print("Model:", response.model)
    print("Content:", response.choices[0].message.content)
    print("Usage:", response.usage)
    print(f"Latency: {latency_ms:.2f} ms")


if __name__ == "__main__":
    asyncio.run(main())