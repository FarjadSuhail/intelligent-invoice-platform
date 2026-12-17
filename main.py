from pydantic import BaseModel, Field, ConfigDict, model_validator
from typing import Self

import math


class TokenAnalysis(BaseModel):
    model_config = ConfigDict(strict=True)

    encoding_name: str = Field(min_length=1)
    character_count: int = Field(ge=0)
    word_count: int = Field(ge=0)
    token_count: int = Field(ge=0)
    tokens_per_word: float | None = Field(ge=0)

    @model_validator(mode="after")
    def validate_ratio(self) -> Self:
    if self.word_count == 0:
        if self.tokens_per_word is not None:
            raise ValueError(
                "tokens_per_word must be None when word_count is zero"
            )
    else:
        expected_ratio = self.token_count / self.word_count

        if self.tokens_per_word is None or not math.isclose(
            expected_ratio, self.tokens_per_word
        ):
            raise ValueError(
                "tokens_per_word must equal token_count / word_count"
            )

    return self

