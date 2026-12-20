import pytest

from intelligent_invoice_platform.schemas import TokenAnalysis
from intelligent_invoice_platform.token_analyzer import analyze_text


@pytest.mark.parametrize(
    "text, encoding_name, character_count, word_count, token_count, tokens_per_word",
    [
        ("Hello World", "o200k_base", 11, 2, 2, 1.0),
        ("", "o200k_base", 0, 0, 0, None),
        ("   ", "o200k_base", 3, 0, 1, None),
        (
            "Kraftfahrzeughaftpflichtversicherung",
            "o200k_base",
            36,
            1,
            7,
            7.0,
        ),
        (
            "Kraftfahrzeughaftpflichtversicherung",
            "cl100k_base",
            36,
            1,
            11,
            11.0,
        ),
    ],
    ids=[
        "english-text",
        "empty-text",
        "whitespace-only",
        "german-o200k",
        "german-cl100k",
    ],
)
def test_analyze_text(
    text: str,
    encoding_name: str,
    character_count: int,
    word_count: int,
    token_count: int,
    tokens_per_word: float | None,
) -> None:
    # Act
    result = analyze_text(text, encoding_name)

    # Assert
    assert isinstance(result, TokenAnalysis)
    assert result.encoding_name == encoding_name
    assert result.character_count == character_count
    assert result.word_count == word_count
    assert result.token_count == token_count
    assert result.tokens_per_word == tokens_per_word


def test_unsupported_encoding() -> None:
    with pytest.raises(ValueError, match="unknown_base"):
        analyze_text("Hello World", "unknown_base")


def test_literal_special_token() -> None:
    result = analyze_text("<|endoftext|>")

    assert result.character_count == 13
    assert result.word_count == 1
    assert result.token_count > 1
    assert result.tokens_per_word == float(result.token_count)


def test_mixed_whitespace() -> None:
    result = analyze_text("Hello\tWorld\nPython")

    assert result.character_count == 18
    assert result.word_count == 3


def test_fractional_ratio() -> None:
    result = analyze_text("Hello world!")

    assert result.word_count == 2
    assert result.token_count == 3
    assert result.tokens_per_word == 1.5


def test_default_encoding() -> None:
    result = analyze_text("Hello World")

    assert result.encoding_name == "o200k_base"
