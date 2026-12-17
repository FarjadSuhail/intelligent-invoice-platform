from intelligent_invoice_platform.schemas import TokenAnalysis

import pytest
from pydantic import ValidationError


def test_valid_token_analysis() -> None:
    result = TokenAnalysis(
        encoding_name="o200k_base",
        character_count=57,
        word_count=8,
        token_count=11,
        tokens_per_word=1.375,
    )

    assert result.token_count == 11
    assert result.tokens_per_word == 1.375


def test_invalid_ratio() -> None:
    with pytest.raises(ValidationError, match="tokens_per_word must equal"):
        TokenAnalysis(
            encoding_name="o200k_base",
            character_count=57,
            word_count=8,
            token_count=11,
            tokens_per_word=2.5,
        )


def test_empty_text() -> None:
    result = TokenAnalysis(
        encoding_name="o200k_base",
        character_count=0,
        word_count=0,
        token_count=0,
        tokens_per_word=None,
    )

    assert result.token_count == 0
    assert result.tokens_per_word is None


def test_whitespace_only_text() -> None:
    result = TokenAnalysis(
        encoding_name="o200k_base",
        character_count=3,
        word_count=0,
        token_count=1,
        tokens_per_word=None,
    )

    assert result.token_count == 1
    assert result.tokens_per_word is None


@pytest.mark.parametrize(
    "character_count, word_count, token_count, tokens_per_word",
    [(57, 8, 11, 1.375), (0, 0, 0, None), (3, 0, 1, None)],
    ids=[
        "TS-01-valid-text",
        "TS-02-empty-text",
        "TS-03-whitespace-only",
    ],
)
def test_valid_token_analysis(
    character_count: int,
    word_count: int,
    token_count: int,
    tokens_per_word: float | None,
) -> None:
    # Construct TokenAnalysis using the parameters
    result = TokenAnalysis(
        encoding_name="o200k_base",
        character_count=character_count,
        word_count=word_count,
        token_count=token_count,
        tokens_per_word=tokens_per_word,
    )
    # Assert all four numerical metrics
    assert result.character_count == character_count
    assert result.word_count == word_count
    assert result.token_count == token_count
    assert result.tokens_per_word == tokens_per_word


@pytest.mark.parametrize(
    "word_count, token_count, tokens_per_word, error_message",
    [
        (8, 11, 2.5, "tokens_per_word must equal"),
        (0, 1, 1.0, "tokens_per_word must be None"),
        (8, 11, None, "tokens_per_word must equal"),
    ],
    ids=[
        "TS-05-incorrect-ratio",
        "TS-06-zero-words-with-ratio",
        "TS-07-positive-words-with-none",
    ],
)
def test_invalid_ratio(
    word_count: int,
    token_count: int,
    tokens_per_word: float | None,
    error_message: str,
) -> None:

    # Your implementation here
    with pytest.raises(ValidationError, match=error_message):
        TokenAnalysis(
            encoding_name="o200k_base",
            character_count=57,
            word_count=word_count,
            token_count=token_count,
            tokens_per_word=tokens_per_word,
        )


@pytest.mark.parametrize(
    "field_name, invalid_value, expected_error",
    [
        ("character_count", -1, "greater_than_equal"),
        ("token_count", "11", "int_type"),
        ("encoding_name", "", "string_too_short"),
    ],
    ids=[
        "TS-04-negative-count",
        "TS-08-invalid-type",
        "TS-09-empty-encoding",
    ],
)
def test_invalid_field(
    field_name: str,
    invalid_value: int | str,
    expected_error: str,
) -> None:
    data = {
        "encoding_name": "o200k_base",
        "character_count": 57,
        "word_count": 8,
        "token_count": 11,
        "tokens_per_word": 1.375,
    }

    # Replace the relevant field with its invalid value
    data[field_name] = invalid_value

    with pytest.raises(ValidationError) as exc_info:
        TokenAnalysis.model_validate(data)
    print(exc_info.value.errors())


def test_missing_ratio() -> None:
    data = {
        "encoding_name": "o200k_base",
        "character_count": 57,
        "word_count": 8,
        "token_count": 11,
    }

    with pytest.raises(ValidationError) as exc_info:
        TokenAnalysis.model_validate(data)

    errors = exc_info.value.errors()

    assert errors[0]["type"] == "missing"
    assert errors[0]["loc"] == ("tokens_per_word",)
