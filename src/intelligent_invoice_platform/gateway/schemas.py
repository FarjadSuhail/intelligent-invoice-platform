from typing import Literal, Self, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class Message(BaseModel):
    model_config = ConfigDict(strict=True)

    role: Literal["system", "user", "assistant"]
    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("Content must not be blank")

        return value


class GenerationConfig(BaseModel):
    model_config = ConfigDict(strict=True)

    temperature: float = Field(default=0.0, ge=0, le=2)
    top_p: float = Field(default=1.0, gt=0, le=1)
    top_k: int | None = Field(default=None, ge=1)
    max_output_tokens: int = Field(default=1000, gt=0)


class TokenUsage(BaseModel):
    model_config = ConfigDict(strict=True)

    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    total_tokens: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_total_tokens(self) -> Self:
        if (
            self.input_tokens is not None
            and self.output_tokens is not None
            and self.total_tokens is not None
        ):
            expected_total = self.input_tokens + self.output_tokens

            if expected_total != self.total_tokens:
                raise ValueError(
                    "total_tokens must equal input_tokens + output_tokens"
                )

        return self


class LLMRequest(BaseModel):
    model_config = ConfigDict(strict=True)

    model: str = Field(min_length=1)
    messages: list[Message] = Field(min_length=1)
    generation_config: GenerationConfig = Field(
        default_factory=GenerationConfig
    )
    response_schema: dict[str, Any] | None = None
    
    @field_validator("model")
    @classmethod
    def validate_model(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("Model identifier must not be blank")

        return value


class LLMResponse(BaseModel):
    model_config = ConfigDict(strict=True)

    content: str
    model: str = Field(min_length=1)
    provider: str = Field(min_length=1)
    usage: TokenUsage = Field(default_factory=TokenUsage)
    latency_ms: float = Field(ge=0, allow_inf_nan=False)
    finish_reason: str | None = None

    @field_validator("model", "provider")
    @classmethod
    def validate_identifier(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("Identifier must not be blank")

        return value