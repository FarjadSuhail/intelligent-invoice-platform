from typing import Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ToolCall(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )
    name: str
    arguments: dict[str, Any]
    id: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Tool name must not be blank")

        return value


class Message(BaseModel):
    model_config = ConfigDict(strict=True)

    role: Literal["system", "user", "assistant", "tool"]
    content: str

    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_name: str | None = None
    tool_call_id: str | None = None

    @model_validator(mode="after")
    def validate_message(self) -> Self:
        # Rule 1: Validate message content.
        if self.role == "assistant":
            if not self.content.strip() and not self.tool_calls:
                raise ValueError("Assistant message requires content or tool calls")
        else:
            if not self.content.strip():
                raise ValueError("Content must not be blank")

        # Rule 2: Only assistant messages can request tools.
        if self.role != "assistant" and self.tool_calls:
            raise ValueError("Only assistant messages can contain tool calls")

        # Rule 3: Tool messages require a tool name.
        if self.role == "tool":
            if self.tool_name is None or not self.tool_name.strip():
                raise ValueError("Tool name is required")

            if self.tool_call_id is not None and not self.tool_call_id.strip():
                raise ValueError("Tool call ID must not be blank")

        # Rule 4: Tool result metadata belongs to tool messages.
        else:
            if self.tool_name is not None:
                raise ValueError("Only tool messages can contain a tool name")

            if self.tool_call_id is not None:
                raise ValueError("Only tool messages can contain a tool call ID")

        return self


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
                raise ValueError("total_tokens must equal input_tokens + output_tokens")

        return self


class LLMRequest(BaseModel):
    model_config = ConfigDict(strict=True)

    model: str = Field(min_length=1)
    messages: list[Message] = Field(min_length=1)
    generation_config: GenerationConfig = Field(default_factory=GenerationConfig)
    response_schema: dict[str, Any] | None = None
    tools: list[dict[str, Any]] | None = None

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
    tool_calls: list[ToolCall] = Field(default_factory=list)

    @field_validator("model", "provider")
    @classmethod
    def validate_identifier(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("Identifier must not be blank")

        return value
