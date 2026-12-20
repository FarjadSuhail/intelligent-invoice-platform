import tiktoken

from intelligent_invoice_platform.schemas import TokenAnalysis


SUPPORTED_ENCODINGS = frozenset(
    {
        "o200k_base",
        "cl100k_base",
    }
)


def analyze_text(
    text: str,
    encoding_name: str = "o200k_base",
) -> TokenAnalysis:
    if encoding_name not in SUPPORTED_ENCODINGS:
        raise ValueError(f"Unsupported encoding: {encoding_name}")

    encoding = tiktoken.get_encoding(encoding_name)
    character_count = len(text)
    word_count = len(text.split())
    token_count = len(encoding.encode_ordinary(text))
    if word_count == 0:
        tokens_per_word = None
    else:
        tokens_per_word = token_count / word_count

    return TokenAnalysis(
        encoding_name=encoding_name,
        character_count=character_count,
        word_count=word_count,
        token_count=token_count,
        tokens_per_word=tokens_per_word,
    )
