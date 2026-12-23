# LLM-001 — Token Analysis: Interview & Revision Guide

**Project:** Intelligent Invoice Processing Platform | **Phase 2, Week 6**

## 1. Essential LLM concepts

- **Autoregressive generation:** An LLM predicts a probability distribution over the next token conditioned on previous tokens, selects a token, and repeats. Streaming delivers generated output incrementally; it is not the generation algorithm itself.
- **Tokenization:** Converts text into model-specific token IDs. Tokens may represent words, subwords, punctuation, whitespace or byte sequences. BPE learns frequent merges of adjacent units; it is not a fixed characters-per-token rule.
- **Unicode vs bytes:** Python `len(str)` counts Unicode code points, not UTF-8 bytes or user-perceived graphemes. `len(text.encode('utf-8'))` counts bytes. Individual token byte sequences may not be valid UTF-8; decode the complete sequence when reconstructing text.
- **Tokenizer compatibility:** The same text can have different token counts and IDs across encodings. Never decode IDs with a different encoding. Store encoding metadata with IDs when persistence is needed.
- **Multilingual text:** German compounds may split into more tokens than English text or tokenize differently across vocabularies. Measure representative documents rather than assuming a universal language ratio.
- **Cost and context:** Token counts help estimate cost and context consumption. Raw text counts exclude message framing, system prompts, tools and other provider-specific overhead. Actual provider usage is authoritative for accounting; output tokens must also be budgeted.
- **Special tokens:** `encode()` rejects recognized special-token strings by default. `encode_ordinary()` treats them as ordinary text. This is appropriate for arbitrary invoice text, but does not itself prevent prompt injection or guarantee provider acceptance.

## 2. Tokenizer API cheat sheet

```python
import tiktoken

encoding = tiktoken.get_encoding('o200k_base')
ids = encoding.encode_ordinary('Hello World')
text = encoding.decode(ids)
parts = [encoding.decode_single_token_bytes(i) for i in ids]
assert b''.join(parts).decode('utf-8') == text
```

`encode()` and `encode_ordinary()` return lists of integers, not counts. Use `len(ids)`. `decode_single_token_bytes()` returns bytes, not necessarily independently decodable characters. `encoding_for_model()` can map known model names to encodings; do not silently substitute an unknown model's tokenizer.

## 3. Our implementation and design decisions

```python
import tiktoken
from intelligent_invoice_platform.schemas import TokenAnalysis

SUPPORTED_ENCODINGS = frozenset({'o200k_base', 'cl100k_base'})


def analyze_text(
    text: str, encoding_name: str = 'o200k_base'
) -> TokenAnalysis:
    if encoding_name not in SUPPORTED_ENCODINGS:
        raise ValueError(f'Unsupported encoding: {encoding_name}')
    encoding = tiktoken.get_encoding(encoding_name)
    character_count = len(text)
    word_count = len(text.split())
    token_count = len(encoding.encode_ordinary(text))
    tokens_per_word = None if word_count == 0 else token_count / word_count
    return TokenAnalysis(
        encoding_name=encoding_name,
        character_count=character_count,
        word_count=word_count,
        token_count=token_count,
        tokens_per_word=tokens_per_word,
    )
```

This is a reference implementation reflecting our agreed design, not a fresh inspection of the local repository.

| Decision | Rationale |
|---|---|
| One encoding per call | Single responsibility; compare by calling twice |
| Immutable supported set | Explicit supported scope; no accidental mutation |
| Unsupported encoding raises ValueError | Fail fast; no misleading silent fallback |
| Whitespace-based word count | Simple, documented metric; not linguistic segmentation |
| Zero words → ratio None | Undefined ratio; preserve valid counts |
| No backend rounding | Preserve precision; format at presentation boundary |
| Default o200k_base | Convenience; gateway should explicitly select model-specific encoding |
| Pydantic output | Validated reusable data contract |

### Schema and architecture

`schemas.py` defines the contract; `token_analyzer.py` implements calculations; `tests/` verifies behavior. Dependencies flow toward the schema, not back toward the analyzer. This separates responsibilities and reduces coupling.

```python
import math
from typing import Self
from pydantic import BaseModel, ConfigDict, Field, model_validator


class TokenAnalysis(BaseModel):
    model_config = ConfigDict(strict=True)
    encoding_name: str = Field(min_length=1)
    character_count: int = Field(ge=0)
    word_count: int = Field(ge=0)
    token_count: int = Field(ge=0)
    tokens_per_word: float | None = Field(ge=0)

    @model_validator(mode='after')
    def validate_ratio(self) -> Self:
        if self.word_count == 0:
            if self.tokens_per_word is not None:
                raise ValueError('tokens_per_word must be None when word_count is zero')
        else:
            expected = self.token_count / self.word_count
            if self.tokens_per_word is None or not math.isclose(expected, self.tokens_per_word):
                raise ValueError('tokens_per_word must equal token_count / word_count')
        return self
```

- Type hints support static analysis; they do not automatically enforce runtime types. Pydantic validates model construction. Strict mode reduces coercion (e.g., string `'11'` is rejected for an integer field); it is not universally exact-type checking.
- `Field(ge=0)` checks individual values; a model validator checks relationships across fields. An after validator returns `self` or raises an error. Pydantic wraps validation failures in `ValidationError`.
- Nullable is not the same as optional-to-supply: `float | None` without a default is required but accepts None.
- `math.isclose()` allows small floating-point differences; it is not rounding. `is None` checks identity.

## 4. Testing concepts and examples

**AAA:** Arrange inputs, Act by calling the system under test, Assert independently established expectations.

```python
from intelligent_invoice_platform.token_analyzer import analyze_text
from intelligent_invoice_platform.schemas import TokenAnalysis


def test_analyze_english_text() -> None:
    result = analyze_text('Hello World', 'o200k_base')
    assert isinstance(result, TokenAnalysis)
    assert result.encoding_name == 'o200k_base'
    assert result.character_count == 11
    assert result.word_count == 2
    assert result.token_count == 2
    assert result.tokens_per_word == 1.0
```

**assert vs raise:** `assert condition` raises `AssertionError` when false; use for tests and internal debugging invariants. `raise ValueError(...)` explicitly signals invalid input; use for runtime validation because assertions may be disabled with Python optimization. `pytest.raises` verifies that an expected exception occurs.

```python
import pytest


def test_unsupported_encoding() -> None:
    with pytest.raises(ValueError, match='unknown_base'):
        analyze_text('Hello World', 'unknown_base')
```

- Schema tests supply field values and verify acceptance/rejection. Analyzer tests supply raw text and verify calculated results. Testing only schema construction cannot detect broken analyzer logic.
- Parameterization executes the same test independently for each input/expected-output tuple. IDs make failures readable.
- Avoid deriving expected values from the same implementation under test. Use known fixtures or independently verified reference outputs.
- A passing suite is evidence for covered cases, not proof of universal correctness.

### Cases to remember

| Scenario | Expected behavior |
|---|---|
| Hello World | 11 characters, 2 words, 2 tokens, ratio 1.0 with o200k_base |
| Empty string | All counts zero; ratio None |
| Three spaces | 3 characters, 0 words, 1 token with o200k_base; ratio None |
| German compound | Different token counts across encodings; verify fixed fixtures |
| Tabs/newlines | Whitespace splitting counts words correctly |
| Unknown encoding | ValueError identifying encoding |
| Literal special-token string | Ordinary text tokenization, not control-token interpretation |
| Default argument | o200k_base when encoding omitted |
| Fractional ratio | Preserve precision; use a non-terminating or sufficiently precise ratio to detect rounding |

## 5. High-priority interview questions and model answers

**1. How does an LLM generate text?** It repeatedly predicts the next token conditioned on the preceding sequence, selects a token according to decoding settings, and appends it until a stopping condition is met.

**2. What is a token and why not use words?** A token is a vocabulary unit represented by an ID. Subword tokenization balances vocabulary size and the ability to represent rare words, compounds and multilingual text.

**3. Explain BPE.** Byte-pair encoding learns merges of frequent adjacent units during tokenizer training. At encoding time, learned merge priorities determine how text is segmented. Modern tokenizers may also use pre-tokenization and byte-level representations.

**4. Why can two models tokenize the same sentence differently?** Their vocabularies, merge rules and preprocessing may differ. Token IDs are meaningful only in their corresponding tokenizer.

**5. Why can decoding a single token produce a replacement character?** Its bytes may represent only part of a multibyte UTF-8 character. Inspect raw bytes or decode the full token sequence.

**6. How would you investigate unexpectedly high token usage for German invoices?** Check model/tokenizer mapping, compare representative documents, inspect token splits, distinguish document text from prompts and tool overhead, and reconcile estimates with actual API usage.

**7. How do you estimate LLM request cost?** Estimate input and output tokens separately and multiply by the corresponding model rates. Account for caching or other pricing categories where applicable. Reconcile with provider-reported usage.

**8. Why does tokenization matter for RAG and context windows?** Token-aware chunking and prompt budgeting help avoid exceeding context limits and control cost. Preserve meaningful boundaries and reserve room for instructions and generated output.

**9. What is the difference between encode and encode_ordinary?** The latter treats special-token strings as ordinary text; the former has configurable special-token handling and rejects recognized special strings by default.

**10. Why did you choose None for zero-word ratios?** Division by zero is undefined. None expresses that explicitly without discarding useful character and token counts.

**11. Why use Pydantic if Python already has type hints?** Type hints help static tools; Pydantic enforces runtime data contracts and constraints at model construction. Both serve different purposes.

**12. Field validator vs model validator?** Field validators check or transform individual fields; model validators enforce cross-field invariants such as a ratio matching two counts.

**13. Why separate schema and analyzer?** The schema defines the data contract while the analyzer implements tokenization. This improves cohesion, testability and the ability to replace implementation details.

**14. Why use a default encoding?** It makes simple calls convenient. Explicit encoding selection is preferable when the gateway knows the target model; the default behavior is tested as part of the interface contract.

**15. What is the difference between assert and raise?** Assertions verify conditions, commonly in tests; explicit raises enforce runtime error behavior. Assertions can be disabled, so they should not enforce public input validation.

**16. How do you know your analyzer tests are meaningful?** They call the actual analyzer with raw inputs and compare outputs against independent expectations. Negative and edge cases exercise failure paths and boundary conditions.

**17. How would you productionize this component?** Add deterministic CI, pin dependencies, document tokenizer mappings and limitations, test representative multilingual documents, enforce request size limits at the service boundary, and reconcile estimated counts with provider usage. Avoid logging sensitive invoice text.

**18. Does this component prevent prompt injection?** No. It counts tokens and handles literal special-token strings. Prompt injection requires separate controls around untrusted documents, model instructions, tools and downstream actions.

## 6. Project defense (60-second answer)

I implemented a reusable token analysis component for a multilingual invoice processing platform. It supports two explicitly selected tokenizers, returns a strict Pydantic data contract and handles empty text, whitespace, unsupported encodings and literal special-token strings. I separated tokenization logic from schema validation and tested the actual calculations using independently defined expectations. The component will support model-aware context and cost estimation in our LLM gateway. Raw text token counts are estimates, not provider billing records. The local test suite passed according to my development run; CI and deployment are separate delivery steps.

## 7. Delivery checklist

```powershell
uv run ruff format src tests
uv run ruff check src tests
uv run mypy src
uv run pytest -v
```

Commit the analyzer, tests and documentation; review the diff before pushing. CI configuration and interview assessment should be tracked separately if not yet completed. Do not claim measured performance or production deployment without evidence.

**Next learning topic:** Embeddings and vector representations (LLM-002).
