# Week 6 · Lesson 1 — LLM-001
## Schema implementation, testing and Git checkpoint
17 December 2026 | Intelligent Invoice Processing Platform

## Progress
- Tokenization theory and exploratory English/German comparisons completed previously.
- Requirements and architecture agreed: reusable token analysis, two encodings, structured output, no rounding, undefined ratio represented by None.
- Repository: `intelligent-invoice-platform`, using `src/intelligent_invoice_platform/`.
- Schema Ruff formatting, lint and mypy checks passed according to terminal output.
- Nine schema test scenarios passed according to learner reports and terminal output. Final structured assertions and TS-10 are supplied below but have not been verified.
- Token analyzer implementation has not started. Do not advance to embeddings or other topics yet.

## Architecture and decisions
`token_analyzer.py` calculates metrics; `schemas.py` validates the data contract. Keep dependencies directed from analyzer to schema, not the reverse. One encoding per call; compare encodings through separate calls. Unsupported encodings must raise ValueError rather than silently fall back. Word count means `len(text.split())`, not linguistic word segmentation. Raw token counts are estimates for API budgets, not exact billed usage.

## Completed schema
File: `src/intelligent_invoice_platform/schemas.py`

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
```

### Concepts to revise
- Type hints support static checking; Pydantic validates at runtime. Ruff checks style/lint; mypy checks static types; pytest checks behavior.
- `ConfigDict(strict=True)` applies strict validation across the model; field-level strictness is useful for selective policies. Strict validation rejects a string such as `"11"` for an integer field. Strictness does not universally mean exact Python type identity (e.g. float fields may accept integers).
- `Field(ge=0)` checks a nonnegative value; `min_length=1` checks nonempty strings. It does not check supported encoding names.
- Required nullable: `float | None` without a default requires the field to be supplied, but accepts None.
- `@model_validator(mode="after")` checks relationships after successful field validation. Return `self` on success; raise ValueError on failure. Pydantic exposes that failure as ValidationError.
- `math.isclose` handles floating-point comparison with tolerance (default relative tolerance 1e-9, absolute tolerance 0). Short-circuit `or` prevents comparing None with a number. The zero-word branch prevents division by zero.
- Whitespace may consume tokens despite having zero words. The schema checks consistency, not whether counts match actual text.

## Important interview distinctions
| Mechanism | Purpose |
|---|---|
| `assert condition` | Raises AssertionError when false; verifies expected behavior in a test. |
| `raise ValueError(...)` | Explicitly signals an invalid condition in application code. |
| `pytest.raises(ValidationError)` | Passes when the expected exception occurs inside its context; fails if no exception occurs. |
| `pytest.mark.parametrize` | Runs independent cases from one function; each case receives its own arguments. |

A negative test passes when the application correctly rejects invalid input. Do not use assert for production input validation: Python optimization can disable assertions.

### Data contract vs business logic
`TokenAnalysis(character_count=57, ...)` followed by `assert result.character_count == 57` checks preservation, not calculation. This is a low-value assertion when the model merely stores the field. In the future, `analyze_text("Hello world")` followed by `assert result.character_count == 11` checks actual computation. Prioritize custom validation and calculated behavior rather than retesting library internals unnecessarily.

### Testing techniques
- Arrange, Act, Assert (AAA): prepare inputs, execute component, verify behavior.
- Positive tests accept valid data; negative tests reject invalid data; edge cases cover boundaries.
- Parameterization follows DRY. Do not hardcode or overwrite parameterized inputs inside the test: this can create false positives.
- Test isolation: keep unrelated fields constant and change only the relevant input.
- `data[field_name] = invalid_value` modifies a dynamic dictionary key; assigning `field_name` itself does not modify the dictionary.
- `model_validate(data)` validates a dictionary; `**data` unpacks keyword arguments.
- `pytest.raises(..., match=...)` checks exception type and regex message. `as exc_info` captures the exception; `exc_info.value.errors()` returns structured Pydantic errors. Check `type` and `loc` to verify the intended failure.
- Debugging lesson: DID NOT RAISE means the expected exception never occurred. Inspect actual inputs before changing production code. All three dynamic field tests passed after correction.

## Consolidated test code
File: `tests/test_schemas.py`. This is the proposed final version; the final assertions and missing-field case still require execution.

```python
import pytest
from pydantic import ValidationError

from intelligent_invoice_platform.schemas import TokenAnalysis


@pytest.mark.parametrize(
    "character_count, word_count, token_count, tokens_per_word",
    [(57, 8, 11, 1.375), (0, 0, 0, None), (3, 0, 1, None)],
    ids=["TS-01-valid-text", "TS-02-empty-text", "TS-03-whitespace-only"],
)
def test_valid_token_analysis(
    character_count: int,
    word_count: int,
    token_count: int,
    tokens_per_word: float | None,
) -> None:
    result = TokenAnalysis(
        encoding_name="o200k_base",
        character_count=character_count,
        word_count=word_count,
        token_count=token_count,
        tokens_per_word=tokens_per_word,
    )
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
    ids=["TS-05-incorrect-ratio", "TS-06-zero-words-with-ratio",
         "TS-07-positive-words-with-none"],
)
def test_invalid_ratio(
    word_count: int,
    token_count: int,
    tokens_per_word: float | None,
    error_message: str,
) -> None:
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
    ids=["TS-04-negative-count", "TS-08-invalid-type", "TS-09-empty-encoding"],
)
def test_invalid_field(
    field_name: str, invalid_value: int | str, expected_error: str
) -> None:
    data = {
        "encoding_name": "o200k_base",
        "character_count": 57,
        "word_count": 8,
        "token_count": 11,
        "tokens_per_word": 1.375,
    }
    data[field_name] = invalid_value
    with pytest.raises(ValidationError) as exc_info:
        TokenAnalysis.model_validate(data)
    errors = exc_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["type"] == expected_error
    assert errors[0]["loc"] == (field_name,)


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
    assert len(errors) == 1
    assert errors[0]["type"] == "missing"
    assert errors[0]["loc"] == ("tokens_per_word",)
```

## Git checkpoint (PowerShell, repository root)
First save the final tests and verify:

```powershell
uv run ruff format src tests
uv run ruff check src tests
uv run mypy src
uv run pytest -v
```

Expected: ten schema cases pass (not yet confirmed). Inspect repository state and remote before committing:

```powershell
git status
git branch --show-current
git remote -v
git diff
```

Stage only intended files; review dependency changes if present. Do not commit credentials or .env files.

```powershell
git add src/intelligent_invoice_platform/schemas.py tests/test_schemas.py
git diff --cached
git commit -m "feat(llm-001): add token analysis schema and validation tests"
git push -u origin HEAD
```

Assumes an existing origin and authenticated GitHub access. If origin is missing, create/connect the intended GitHub repository first. If working on a feature branch, open a PR, review and merge it before branching from updated main:

```powershell
git switch main
git pull --ff-only origin main
git switch -c feature/llm-001-token-analyzer
```

If the schema PR is not merged yet and you deliberately want a dependent branch, create the new branch from the committed schema branch instead. Do not lose uncommitted changes. No Git operation has been executed by the assistant on the local repository.

## Next session — exact continuation point
Week 6, Lesson 1, LLM-001: implement `src/intelligent_invoice_platform/token_analyzer.py` on the new branch. First confirm final test output and Git status. No need to repeat schema/pytest theory.

```python
def analyze_text(
    text: str, encoding_name: str = "o200k_base"
) -> TokenAnalysis:
    ...
```

Support o200k_base and cl100k_base; reject unknown names; calculate character count, whitespace word count, token count and unrounded ratio; return None for zero words; return TokenAnalysis. Address literal special-token strings in arbitrary text before finalizing tokenization behavior. Test actual English, German, compound, JSON, Python, empty and whitespace inputs. Add CI and documentation after implementation. No flagship insurance project work.

Teaching preference: increase pace, learner implements first, explain unfamiliar concepts briefly, review code and interview implications; do not advance to another lesson until learner explicitly agrees.
