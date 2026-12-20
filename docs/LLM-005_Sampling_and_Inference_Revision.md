# LLM-005 — Sampling and Inference Parameters

Phase 2 · Week 6 · Lesson 5 | Intelligent Invoice Processing Platform

## 1. Next-token prediction, logits and Softmax

A decoder-only LLM generates tokens autoregressively. Its language modeling head projects the final contextual representation into vocabulary-sized logits: raw, unnormalized scores, one per output token. Logits can be positive, negative or zero.

Softmax converts logits into probabilities: `p_i = exp(z_i) / sum(exp(z_j))`. Probabilities sum to one. In practice, implementations use numerically stable Softmax.

Example: `The invoice must be paid within 30` could yield candidate logits for days (4.2), hours (2.8), weeks (1.5), months (0.9), years (-1.2). These are illustrative, not measured model outputs.

## 2. Greedy decoding vs. sampling

- Greedy decoding selects the highest-scoring token at each step.
- Sampling draws a token from a probability distribution.
- Neither guarantees factual accuracy or valid JSON.

Example: EUR 70%, USD 20%, GBP 10%. Greedy selects EUR; sampling can select GBP with probability 10% before additional filtering.

For invoice extraction, prefer predictable generation, structured output constraints, and deterministic business validation. Consistently wrong output is still wrong.

## 3. Temperature

For positive temperature T, the distribution is `softmax(logits / T)`.

| Temperature | Effect |
|---|---|
| 0 | Typically greedy decoding when supported; not literal division by zero |
| 0.1–0.5 | Sharper distribution, stronger preference for high-scoring tokens |
| 1 | Original distribution |
| Above 1 | Flatter distribution, more diversity |

Temperature changes selection behavior, not model weights or knowledge. Temperature zero does not guarantee identical API responses: numerical precision, batching, hardware and model changes may affect results.

## 4. Top-k sampling

Keep the k highest-scoring candidates, exclude the others, renormalize probabilities and sample. The candidate set is recalculated at each generation step.

With a vocabulary of 100,000 and top_k=10, only ten candidates are eligible (assuming no other restrictions). Rank 11 is excluded at that step. Top-k=1 effectively implements greedy decoding.

## 5. Top-p (nucleus) sampling

Keep the smallest set of highest-probability tokens whose cumulative probability reaches or exceeds p. Renormalize and sample from that set.

| Token | Probability | Cumulative | Included at p=0.9? |
|---|---:|---:|---|
| EUR | 50% | 50% | Yes |
| USD | 25% | 75% | Yes |
| GBP | 12% | 87% | Yes |
| CHF | 8% | 95% | Yes |
| JPY | 5% | 100% | No |

CHF is included because it is needed to reach the threshold. Top-p adapts the candidate count to the distribution.

Checkpoint: at p=0.9, distribution A (95%, 2%, 1%, 1%, 1%) retains one token; distribution B (30%, 25%, 20%, 15%, 10%) retains four. Both learner answers were correct.

| Parameter | Controls |
|---|---|
| Temperature | Shape of probability distribution |
| Top-k | Fixed candidate count |
| Top-p | Cumulative probability mass |

## 6. Other inference parameters

| Parameter | Purpose |
|---|---|
| max_tokens | Output budget; exact naming and accounting vary by provider |
| stop | Stops generation at a specified sequence, where supported |
| frequency_penalty | Discourages tokens proportional to occurrence count under standard implementation |
| presence_penalty | Discourages previously occurring tokens regardless of count under standard implementation |
| seed | May improve reproducibility, not guarantee it |

For `invoice invoice payment`, a positive frequency penalty penalizes invoice twice as much as payment; a presence penalty penalizes both equally. Repeated fields and values can be legitimate in invoice extraction, so start without repetition penalties.

## 7. Application baseline and validation

Proposed configuration (not yet benchmarked):

```python
generation_config = {
    "temperature": 0.0,
    "top_p": 1.0,
    "max_tokens": 2000,
    "frequency_penalty": 0.0,
    "presence_penalty": 0.0,
}
```

Only send supported parameters to the chosen provider/model. Output budget must also respect context capacity and model output limits. Evaluate settings on labeled synthetic invoices; no accuracy or latency results have been measured in this lesson.

If the invoice total is wrong, diagnose the source: incorrect extraction calls for checking PDF/OCR text, prompt, schema and model; incorrect arithmetic calls for fixing deterministic Python logic. Use Decimal for monetary calculations, respecting currency rounding and invoice-specific tax rules. Validate net, tax and total; flag discrepancies or missing data for human review rather than inventing values. Increasing temperature is not a reliable factual accuracy fix.

## 8. Multi-provider gateway design decision

Reject explicitly requested unsupported parameters with a meaningful error rather than silently dropping them or switching providers. This preserves transparency, fail-fast behavior and predictable contracts. Automatic switching can change cost, privacy and latency.

Example proposed HTTP 400 response:

```json
{
  "error": {
    "code": "UNSUPPORTED_PARAMETER",
    "message": "The selected provider does not support top_k.",
    "parameter": "top_k"
  }
}
```

Provider/model capabilities and parameter mappings will be implemented in LLM-006. The HTTP contract is proposed, not implemented.

## 9. Training stages vs. inference

A common simplified pipeline (not universal):

1. **Pretraining:** learn language patterns and general knowledge, commonly through next-token prediction. Backpropagation and optimization update weights. Result: base model.
2. **Supervised fine-tuning (SFT):** train on instruction-response examples, such as German invoice text paired with correct JSON.
3. **Preference alignment:** improve preferred behavior using methods such as RLHF (Reinforcement Learning from Human Feedback), DPO (Direct Preference Optimization), or RLAIF (Reinforcement Learning from AI Feedback). DPO is a preference optimization method, not itself reinforcement learning.
4. **Inference:** use the trained model to generate predictions without updating weights.

| Property | Training | Inference |
|---|---|---|
| Forward pass | Yes | Yes |
| Backpropagation | Typically yes | No in ordinary generation |
| Parameter updates | Yes | No |
| Temperature/top-p | Not typical training controls | Generation controls |
| KV cache | Not typical in standard training | Common generation optimization |

Improving prompts and providing examples is inference-time in-context learning. Changing temperature is inference configuration. Fine-tuning on 1,000 labeled German invoices trains model parameters or additional adapters. Start with prompt engineering, structured output and evaluation before considering fine-tuning.

## 10. Interview questions and answers

1. **What are logits?** Raw scores over candidate output tokens before probability normalization.
2. **Why use Softmax?** To transform logits into a normalized probability distribution.
3. **Greedy decoding vs. sampling?** Greedy selects the highest score; sampling draws from a distribution.
4. **What does temperature do?** Scales logits before Softmax, controlling distribution sharpness.
5. **Does temperature zero guarantee reproducibility?** No; numerical and serving differences can still affect outputs.
6. **Does low temperature guarantee accuracy?** No. It reduces sampling randomness, not factual errors.
7. **What is top-k?** Restrict sampling to the k highest-scoring candidates.
8. **What is top-p?** Retain the smallest ranked candidate set reaching the cumulative probability threshold.
9. **Why is top-p adaptive?** Candidate count changes with the shape of the distribution.
10. **What does top-k=1 do?** Effectively greedy decoding.
11. **What is the difference between frequency and presence penalties?** Frequency depends on occurrence count; presence depends on whether a token occurred.
12. **How would you configure invoice extraction?** Start with low randomness, bounded output, no unnecessary penalties, structured output and deterministic validation; evaluate against labeled data.
13. **How do you handle unsupported provider parameters?** Reject explicitly requested unsupported options with a clear error by default.
14. **What is pretraining?** Large-scale parameter learning, commonly through next-token prediction for decoder-only models.
15. **What is SFT?** Training on supervised examples of desired responses.
16. **What is preference alignment?** Optimizing behavior toward preferred responses using preference feedback or related methods.
17. **Does prompting update weights?** No; ordinary prompting operates at inference time.
18. **When would you consider fine-tuning?** After evaluating prompt, model and data improvements, when a persistent task-specific gap justifies training and maintenance costs.
19. **How would you fix incorrect invoice arithmetic?** Separate extraction errors from calculation errors; validate extracted values with deterministic Decimal arithmetic and flag discrepancies.
20. **How do generation settings relate to context budgeting?** Reserve output capacity, check model-specific limits and account for input overhead before calling the provider.

## 11. Progress and next step

LLM-005 conceptual checkpoint completed. Exercises used mathematical simulations and hypothetical examples, not real provider calls. No new application code or measured benchmark was completed in this lesson.

Next: **LLM-006 — Provider Abstraction and Benchmarking**. Return to `intelligent-invoice-platform`: define requirements, typed request/response contracts, provider interface, first real provider call, token usage and latency measurements, and tests. Reuse LLM-001 token analyzer and LLM-004 context budgeting utility; verify their tests in the repository.
