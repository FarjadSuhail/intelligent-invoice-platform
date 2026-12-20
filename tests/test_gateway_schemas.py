import pytest
from pydantic import ValidationError

from intelligent_invoice_platform.gateway.schemas import (
    GenerationConfig,
    LLMRequest,
    LLMResponse,
    Message,
    TokenUsage,
)


@pytest.mark.parametrize("role", ["system", "user", "assistant"])
def test_message_valid_roles(role):
    message = Message(
        role=role,
        content="Extract invoice information.",
    )

    assert message.role == role


def test_message_invalid_role():
    with pytest.raises(ValidationError):
        Message(
            role="customer",
            content="Extract invoice information.",
        )


@pytest.mark.parametrize("content", ["", "   ", "\n\t"])
def test_message_rejects_blank_content(content):
    with pytest.raises(ValidationError):
        Message(role="user", content=content)


def test_message_rejects_invalid_content_type():
    with pytest.raises(ValidationError):
        Message(role="user", content=123)


def test_message_preserves_formatting():
    content = "  Invoice details:\n  Total: 1190 EUR  "

    message = Message(role="user", content=content)

    assert message.content == content
    

def test_generation_config_defaults():
    config = GenerationConfig()

    assert config.temperature == 0.0
    assert config.top_p == 1.0
    assert config.top_k is None
    assert config.max_output_tokens == 1000


def test_generation_config_valid_boundaries():
    config = GenerationConfig(
        temperature=2.0,
        top_p=1.0,
        top_k=1,
        max_output_tokens=1,
    )

    assert config.temperature == 2.0
    assert config.top_k == 1


@pytest.mark.parametrize(
    "field_name, invalid_value",
    [
        ("temperature", -0.1),
        ("temperature", 2.1),
        ("temperature", None),
        ("top_p", 0.0),
        ("top_p", 1.1),
        ("top_k", 0),
        ("top_k", "50"),
        ("max_output_tokens", 0),
        ("max_output_tokens", -100),
    ],
)
def test_generation_config_invalid_values(
    field_name, invalid_value
):
    with pytest.raises(ValidationError) as exc_info:
        GenerationConfig.model_validate(
            {field_name: invalid_value}
        )

    assert exc_info.value.errors()[0]["loc"] == (field_name,)
    
@pytest.mark.parametrize(
    "input_tokens, output_tokens, total_tokens",
    [
        (500, 200, 700),
        (500, 200, None),
        (500, None, None),
        (None, None, None),
        (0, 0, 0),
    ],
)
def test_token_usage_valid(
    input_tokens, output_tokens, total_tokens
):
    usage = TokenUsage(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
    )

    assert usage.input_tokens == input_tokens
    assert usage.output_tokens == output_tokens
    assert usage.total_tokens == total_tokens


def test_token_usage_inconsistent_total():
    with pytest.raises(
        ValidationError,
        match="total_tokens must equal",
    ):
        TokenUsage(
            input_tokens=500,
            output_tokens=200,
            total_tokens=900,
        )


@pytest.mark.parametrize(
    "field_name",
    ["input_tokens", "output_tokens", "total_tokens"],
)
def test_token_usage_negative_values(field_name):
    with pytest.raises(ValidationError) as exc_info:
        TokenUsage.model_validate({field_name: -1})

    assert exc_info.value.errors()[0]["loc"] == (field_name,)
    
def test_llm_request_valid():
    request = LLMRequest(
        model="test-model",
        messages=[
            Message(role="user", content="Extract invoice total.")
        ],
    )

    assert request.model == "test-model"
    assert len(request.messages) == 1
    assert isinstance(
        request.generation_config, GenerationConfig
    )
    assert request.generation_config.temperature == 0.0


@pytest.mark.parametrize("model", ["", "   "])
def test_llm_request_blank_model(model):
    with pytest.raises(ValidationError):
        LLMRequest(
            model=model,
            messages=[
                Message(role="user", content="Extract total.")
            ],
        )


def test_llm_request_empty_messages():
    with pytest.raises(ValidationError):
        LLMRequest(model="test-model", messages=[])


def test_llm_request_invalid_nested_message():
    with pytest.raises(ValidationError) as exc_info:
        LLMRequest.model_validate(
            {
                "model": "test-model",
                "messages": [
                    {"role": "customer", "content": "Hello"}
                ],
            }
        )

    assert exc_info.value.errors()[0]["loc"] == (
        "messages", 0, "role"
    )


def test_llm_request_invalid_nested_config():
    with pytest.raises(ValidationError) as exc_info:
        LLMRequest.model_validate(
            {
                "model": "test-model",
                "messages": [
                    {"role": "user", "content": "Hello"}
                ],
                "generation_config": {"temperature": 5.0},
            }
        )

    assert exc_info.value.errors()[0]["loc"] == (
        "generation_config", "temperature"
    )


def test_llm_request_independent_default_configs():
    request_a = LLMRequest(
        model="test-model",
        messages=[Message(role="user", content="Hello")],
    )

    request_b = LLMRequest(
        model="test-model",
        messages=[Message(role="user", content="Hello")],
    )

    request_a.generation_config.temperature = 0.8

    assert request_b.generation_config.temperature == 0.0
    assert (
        request_a.generation_config
        is not request_b.generation_config
    )
    
def test_llm_response_valid():
    response = LLMResponse(
        content="1190 EUR",
        model="test-model",
        provider="test-provider",
        usage=TokenUsage(
            input_tokens=100,
            output_tokens=10,
            total_tokens=110,
        ),
        latency_ms=250.5,
        finish_reason="stop",
    )

    assert response.content == "1190 EUR"
    assert response.usage.total_tokens == 110
    assert response.latency_ms == 250.5
    assert response.finish_reason == "stop"


def test_llm_response_missing_usage():
    response = LLMResponse(
        content="1190 EUR",
        model="test-model",
        provider="test-provider",
        latency_ms=100.0,
    )

    assert response.usage.input_tokens is None
    assert response.usage.output_tokens is None
    assert response.usage.total_tokens is None
    assert response.finish_reason is None


def test_llm_response_empty_content():
    response = LLMResponse(
        content="",
        model="test-model",
        provider="test-provider",
        latency_ms=100.0,
    )

    assert response.content == ""


@pytest.mark.parametrize(
    "latency",
    [-1.0, float("inf"), float("-inf"), float("nan")],
)
def test_llm_response_invalid_latency(latency):
    with pytest.raises(ValidationError):
        LLMResponse(
            content="Hello",
            model="test-model",
            provider="test-provider",
            latency_ms=latency,
        )


@pytest.mark.parametrize(
    "field_name, invalid_value",
    [
        ("model", ""),
        ("model", "   "),
        ("provider", ""),
        ("provider", "   "),
    ],
)
def test_llm_response_invalid_identifiers(
    field_name, invalid_value
):
    data = {
        "content": "Hello",
        "model": "test-model",
        "provider": "test-provider",
        "latency_ms": 100.0,
    }

    data[field_name] = invalid_value

    with pytest.raises(ValidationError) as exc_info:
        LLMResponse.model_validate(data)

    assert exc_info.value.errors()[0]["loc"] == (field_name,)