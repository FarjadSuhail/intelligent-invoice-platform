
import asyncio
import json

from pydantic import ValidationError

from experiments.prompt_experiment import DOCUMENTS, PROMPTS, evaluate
from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.schemas import (
    GenerationConfig,
    LLMRequest,
)
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_prompts import build_invoice_messages
from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction


async def run_experiment(
    gateway: LLMGateway,
    case: str,
    version: str,
) -> None:
    document = DOCUMENTS[case]
    prompt = PROMPTS[version]

    schema = InvoiceExtraction.model_json_schema()

    request = LLMRequest(
        model="qwen2.5:3b",
        messages=build_invoice_messages(document, prompt),
        generation_config=GenerationConfig(
            temperature=0.0,
            max_output_tokens=500,
        ),
        response_schema=schema,
    )

    print("\n" + "=" * 60)
    print("=== TEST CASE ===")
    print(f"Case: {case}")
    print(f"Prompt: {version}")
    print("Mode: Schema-constrained generation")

    response = await gateway.generate(request)

    print("\n=== RAW MODEL OUTPUT ===")
    print(response.content)

    print("\n=== PYDANTIC VALIDATION ===")

    try:
        invoice = InvoiceExtraction.model_validate_json(
            response.content
        )

        print("Validation: SUCCESS")
        print(invoice.model_dump_json(indent=4))

    except ValidationError as exc:
        print("Validation: FAILED")
        print(exc)

    print("\n=== EVALUATION ===")
    evaluation = evaluate(case, response.content)
    print(json.dumps(evaluation, indent=4))

    print("\n=== METADATA ===")
    print(f"Provider: {response.provider}")
    print(f"Model: {response.model}")
    print(f"Latency: {response.latency_ms:.2f} ms")
    print(f"Finish reason: {response.finish_reason}")
    print(f"Token usage: {response.usage.model_dump()}")


async def main() -> None:
    gateway = LLMGateway(OllamaProvider())

    for case in DOCUMENTS:
        await run_experiment(
            gateway=gateway,
            case=case,
            version="V1",
        )


if __name__ == "__main__":
    asyncio.run(main())
