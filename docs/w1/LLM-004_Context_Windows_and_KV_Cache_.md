# LLM-004 — Context Windows and KV Cache

Phase 2 · Week 6 · Intelligent Invoice Processing Platform

## 1. Context windows and budgeting

A context window is the maximum sequence capacity available to a model during inference. Input can include system instructions, conversation history, user requests, documents, tool definitions and message framing. Generated tokens also consume context capacity. Context is not permanent memory: a stateless API requires relevant history to be supplied again.

Budget rule: `input_tokens + reserved_output_tokens + safety_margin <= context_window`.

Maximum output tokens are a separate model-specific constraint. Raw text tokenizer counts are estimates, not exact provider accounting. Cached input still occupies context capacity.

### Invoice example

| Component | Tokens |
|---|---:|
| System instructions | 500 |
| Invoice | 6000 |
| History | 1000 |
| Reserved output | 1500 |
| Total | 9000 |

For an 8192-token context, this exceeds capacity by 808 tokens. Remove irrelevant history, shorten redundant instructions, use structure-aware document chunking with reconciliation, or select a suitable larger-context model. Never silently discard important invoice fields.

## 2. Prefill and decode

- **Prefill:** processes input token positions, typically in parallel with causal attention, builds KV cache and produces logits for the first generated token.
- **Decode:** generates subsequent tokens autoregressively, typically one new token per sequence per step.
- **TTFT (time to first token):** elapsed time from request to first generated token; includes prefill, network, queuing and scheduling.
- **TPOT (time per output token):** average time per subsequent output token, commonly `(last_token_time - first_token_time)/(output_tokens - 1)` for at least two tokens.
- **TPS:** output tokens per second; define measurement interval explicitly. Decode TPS is approximately the reciprocal of TPOT in seconds.

Prefill is often compute-bound; decode is often memory-bandwidth-bound. These are typical characteristics, not universal rules. A 10,000-token input generally has higher TTFT than a 500-token input under comparable conditions, even with identical output lengths.

## 3. KV cache

Recall attention: Query determines what the current token seeks, Key determines compatibility, Value supplies information.

During prefill, the model computes and stores Keys and Values for input tokens at each attention layer. During decode, it computes Q, K and V for the newly processed token, reuses earlier K and V, and appends the new K and V to the cache. Attention to earlier tokens still occurs.

Example: `The invoice total is` → `100` → `EUR` → `.`. Without caching, a naive implementation recomputes earlier representations at each step. With caching, earlier K and V are reused. Previous Queries are unnecessary for the new token's attention calculation.

### Memory versus computation

KV caching reduces redundant computation at the expense of additional memory. Model weights remain unchanged during inference. For standard full-attention models, logical KV cache size grows approximately linearly with sequence length and concurrent sequences. Actual allocated memory depends on serving implementation.

Approximate KV bytes for a conventional architecture: `2 × layers × KV_heads × head_dimension × cached_tokens × bytes_per_element`, per sequence. The factor 2 represents K and V. This excludes allocator overhead and assumes uniform layers and full attention.

Illustrative GPU example: 24 GB total, 16 GB model weights, 2 GB runtime overhead, 6 GB available for cache. At 1 GB per active request, six requests fit under these assumptions; seven exceed capacity. These are hypothetical numbers, not measurements.

A 10,000-token invoice needs roughly ten times the logical KV storage of a 1,000-token invoice under identical full-attention conditions. Model weights do not grow.

Management techniques: KV quantization, PagedAttention, request scheduling, context management and CPU offloading (potential latency trade-off).

## 4. Prompt caching versus KV caching

KV caching usually refers to reuse within generation. Prompt/prefix caching reuses compatible prefix computation across requests. Provider eligibility, expiration, pricing and cache behavior vary.

Preferred prompt layout:

```text
Static system instructions
Static extraction rules
Static output schema
Dynamic invoice content
Dynamic user request
```

Why order matters: causal attention means later token representations depend on preceding context. Identical instructions after different invoices can produce different contextual K/V representations. Standard prefix caching requires a matching token prefix, not merely identical text somewhere in the prompt. Putting stable content first improves reuse opportunities. It may reduce TTFT and provider costs where cached-token pricing exists, but does not expand the context window.

## 5. Practical implementation — BR-CTX-01

File: `src/intelligent_invoice_platform/context_budget.py`

```python
def fits_context_window(
    input_tokens: int,
    reserved_output_tokens: int,
    context_window: int,
    safety_margin: int = 0,
) -> bool:
    if input_tokens < 0:
        raise ValueError("Input tokens cannot be negative")
    if reserved_output_tokens < 0:
        raise ValueError("Reserved output tokens cannot be negative")
    if safety_margin < 0:
        raise ValueError("Safety margin cannot be negative")
    if context_window <= 0:
        raise ValueError("Context window must be positive")

    total_tokens = input_tokens + reserved_output_tokens + safety_margin
    return total_tokens <= context_window
```

The equivalent comparison is `context_window >= total_tokens`. The reversed comparison was identified and corrected during the lesson. Type hints alone do not enforce runtime types; this utility assumes integer arguments. The safety margin is not a guarantee of API acceptance. Reuse LLM-001's `analyze_text()` for raw text estimates later; this function itself only accepts counts.

### Acceptance criteria and proposed tests

| Input | Output reserve | Context | Margin | Expected |
|---:|---:|---:|---:|---|
| 5000 | 1500 | 8192 | 200 | True |
| 7000 | 1500 | 8192 | 200 | False |
| 6492 | 1500 | 8192 | 200 | True |
| 6493 | 1500 | 8192 | 200 | False |

Also test default margin, zero input/output, each negative count, and zero/negative context limit.

Suggested `tests/test_context_budget.py`:

```python
import pytest
from intelligent_invoice_platform.context_budget import fits_context_window


@pytest.mark.parametrize(
    "input_tokens, output, window, margin, expected",
    [
        (5000, 1500, 8192, 200, True),
        (7000, 1500, 8192, 200, False),
        (6492, 1500, 8192, 200, True),
        (6493, 1500, 8192, 200, False),
        (0, 0, 1, 0, True),
    ],
)
def test_context_budget(input_tokens, output, window, margin, expected):
    assert fits_context_window(input_tokens, output, window, margin) is expected


@pytest.mark.parametrize(
    "args",
    [(-1, 0, 8192, 0), (0, -1, 8192, 0),
     (0, 0, 8192, -1), (0, 0, 0, 0), (0, 0, -1, 0)],
)
def test_invalid_budget(args):
    with pytest.raises(ValueError):
        fits_context_window(*args)


def test_default_margin():
    assert fits_context_window(7000, 1192, 8192) is True
```

Run `uv run pytest -v`, `uv run ruff format src tests`, `uv run ruff check src tests`, and `uv run mypy src`.

## 6. Interview preparation

1. **What is a context window?** The model's supported sequence capacity, including input and generated tokens under its accounting rules.
2. **Context window vs maximum output?** Total sequence capacity vs separate generation limit.
3. **Is context permanent memory?** No; relevant history must be supplied or managed externally.
4. **How do you prevent context overflow?** Estimate input, reserve output, allow overhead, validate model limits and choose a safe handling strategy.
5. **What is prefill?** Processing the prompt and preparing representations/cache for generation.
6. **What is decode?** Autoregressive generation of subsequent tokens.
7. **What is TTFT?** Time from request to first generated token, including more than prefill.
8. **Why do longer prompts increase TTFT?** They generally require more prefill work, absent cache hits or other differing conditions.
9. **What is KV cache?** Stored per-layer Keys and Values reused by subsequent token attention.
10. **Why not cache Queries?** Earlier Queries are not needed for computing the current token's attention output.
11. **Does KV cache eliminate attention?** No; it avoids redundant computation of previous representations.
12. **What is the trade-off?** Faster generation versus additional memory consumption.
13. **Do longer inputs increase model weight memory?** No; they increase sequence-dependent memory such as KV cache.
14. **What is prompt caching?** Reusing compatible prefix computation across requests.
15. **Why place static instructions first?** Identical prefixes have compatible contextual representations under causal attention, enabling standard prefix reuse.
16. **Do cached tokens count toward context limits?** Yes.
17. **How would you handle an oversized invoice?** Preserve critical fields, remove irrelevant context, use structured chunking and reconciliation, or route to a suitable larger-context model subject to policy and cost.

## 7. Checkpoint

Theory and understanding checks completed. Learner correctly explained prefill latency, KV reuse, why Queries are not cached, memory trade-offs and prefix ordering. Context budget comparison corrected. Full implementation and test execution in the learner's repository have not been independently verified; suggested tests above remain to be run.

Next: **LLM-005 — Sampling and Inference Parameters**, then **LLM-006 — Provider Abstraction and Benchmark Baseline**, returning to application development.
