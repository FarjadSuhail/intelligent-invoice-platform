# LLM-003 — Transformer Architecture and Self-Attention

Week 6 | Phase 2 — LLM Engineering | Revision and interview notes

## 1. Transformer fundamentals

A Transformer is a neural network architecture built around attention and feed-forward layers. Tokenization maps text to token IDs; an embedding table maps IDs to learned vectors. Transformer blocks progressively contextualize these vectors. An encoder embedding model may pool the resulting token vectors into a sentence vector; a generative model uses a language-model head to produce next-token logits.

The same token (e.g. bank) can have different contextual representations in financial and river contexts. In causal models, only permitted preceding positions and the current position contribute; bidirectional encoders can also use later positions.

## 2. Self-attention and QKV

- Query (Q): what information is relevant to the current representation?
- Key (K): representation used to determine compatibility with the query.
- Value (V): information vector that contributes to the attention output.
- Q, K and V are generated using learned projections of the input representations.
- Scaled dot-product attention: `softmax(Q @ K.T / sqrt(d_k)) @ V`, with an appropriate attention mask where required.
- Scaling controls the magnitude of dot products; softmax normalizes permitted attention weights to sum to one.
- Attention weights are not guaranteed explanations of model decisions.

Multi-head attention uses multiple learned projections in parallel. Head outputs are concatenated and projected. Different heads can learn different or overlapping relationships; they are not assigned fixed linguistic roles.

Standard head dimension = hidden dimension / number of heads. Example: 1024 / 16 = 64.

## 3. Positional information

Token embeddings encode token identity; positional mechanisms supply order information. “Payment before delivery” and “Delivery before payment” have different meanings despite containing the same words.

| Technique | Mechanism | Example |
|---|---|---|
| Sinusoidal encoding | Add deterministic position vectors | Original Transformer |
| Learned positional embeddings | Add learned position vectors | BERT, GPT-2 |
| RoPE | Rotate Q and K according to position | Llama |
| ALiBi | Distance-dependent attention score bias | BLOOM |

Unmasked self-attention without positional information is permutation-equivariant. Not every architecture adds positional vectors directly to token embeddings.

## 4. Architecture selection

| Architecture | Attention | Typical applications | Examples |
|---|---|---|---|
| Encoder-only | Bidirectional self-attention | Embeddings, classification | BERT, MiniLM |
| Decoder-only | Causal self-attention | Text generation, structured extraction | GPT, Llama, Mistral |
| Encoder-decoder | Encoder self-attention, causal decoder self-attention, cross-attention | Translation, summarization | T5, BART |

These are typical strengths, not strict limitations. A decoder-only LLM can translate too. Causal masking prevents a token position from accessing future positions. In encoder-decoder cross-attention, Q comes from the decoder and K/V come from encoder outputs; in self-attention all three originate from the same sequence.

Invoice platform choices: encoder embedding model for similar invoice retrieval; decoder-only instruction model for JSON extraction; encoder-decoder model as one option for dedicated translation. Evaluate actual quality, latency, cost and privacy before choosing.

## 5. Transformer blocks

- Attention exchanges information between token positions.
- Feed-forward network (FFN) applies learned nonlinear transformations independently to each token position, using shared weights.
- Residual connections add sublayer inputs to outputs and support information/gradient flow.
- Normalization helps stabilize activations and training. Pre-norm and post-norm arrangements differ across architectures.
- Heads operate in parallel within an attention layer; blocks are stacked sequentially.
- 12 blocks with 12 self-attention heads each contain 144 head instances across the stack.

## 6. Practical experiment: inspect MiniLM

Repository: `intelligent-invoice-platform`.
File: `experiments/transformer_inspection.py`.
Dependency already used in LLM-002: `sentence-transformers`.

```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer(
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
transformer = model[0].auto_model
config = transformer.config

print("Model type:", config.model_type)
print("Vocabulary size:", config.vocab_size)
print("Hidden dimension:", config.hidden_size)
print("Transformer layers:", config.num_hidden_layers)
print("Attention heads per layer:", config.num_attention_heads)
print("FFN intermediate size:", config.intermediate_size)
print("Maximum position embeddings:", config.max_position_embeddings)
print("SentenceTransformer input limit:", model.max_seq_length)
print("Sentence embedding dimension:", model.get_sentence_embedding_dimension())
print("Total parameters:", sum(p.numel() for p in model.parameters()))
```

Run: `uv run python experiments/transformer_inspection.py`

### Learner-reported results

| Property | Value |
|---|---:|
| Model type | bert |
| Vocabulary size | 250037 |
| Hidden dimension | 384 |
| Transformer layers | 12 |
| Heads per layer | 12 |
| FFN intermediate size | 1536 |
| Maximum position embeddings | 512 |
| Effective wrapper input limit | 128 |
| Sentence embedding dimension | 384 |
| Total parameters | 117653760 |

Derived values: 32 dimensions per head; 144 head instances; FFN expansion 384 → 1536 → 384. Token embedding matrix: 250037 × 384 = 96014208 parameters (~81.6% of total).

Theoretical weight-only storage (decimal MB): FP32 470.6 MB; FP16 235.3 MB; INT8 117.7 MB; INT4 58.8 MB. These are not measured runtime memory or verified quantized model sizes; metadata, activations, framework overhead and quantization details matter.

## 7. Practical experiment: truncation

```python
text = "The invoice has been paid. " * 100
tokenizer = model.tokenizer
original_tokens = tokenizer(
    text, truncation=False, add_special_tokens=True
)["input_ids"]

# Explicit tokenizer truncation avoids the deprecated model.tokenize method.
processed_tokens = tokenizer(
    text,
    truncation=True,
    max_length=model.max_seq_length,
    add_special_tokens=True,
    return_tensors="pt",
)["input_ids"]
embedding = model.encode(text)
print("Original token count:", len(original_tokens))
print("Processed token count:", processed_tokens.shape[1])
print("Embedding shape:", embedding.shape)
```

Learner's actual run (using the original `model.tokenize([text])` call):

```text
Original token count: 802
Processed token count: 128
Embedding shape: (384,)
```

The original run warned that 802 exceeds the configured 128-token limit and that `model.tokenize` is deprecated in favor of `preprocess`. The revised explicit-tokenizer code above was suggested but not independently executed. The overlength warning arises from deliberately measuring the untruncated input; do not feed those IDs directly to the model.

674 token positions were removed (84.04% of the original count). Special tokens are included in these counts. A valid output shape does not guarantee complete input coverage. The 512-position architectural capacity does not override the 128-token wrapper setting. Increasing that setting requires evaluation; architectural capacity is not proof of quality at longer lengths.

## 8. Production design: prevent silent information loss

For a 600-token invoice, a 128-token cap retains at most 128 positions and discards approximately 79% of the original positions if truncated. Invoice totals, tax and payment deadlines near the end may be lost.

- Count using the actual embedding model tokenizer, not an unrelated LLM tokenizer.
- Chunk documents within the effective limit, reserving room for special tokens and any prefixes.
- Preserve meaningful sections, tables and field relationships; use overlap where appropriate.
- Process every chunk and retain document ID, chunk ID and source location metadata.
- Monitor truncation and test that critical fields remain covered. Chunking alone does not guarantee correct retrieval or extraction.
- Use deterministic business validation and human review for uncertain invoice extraction.

## 9. Interview questions and model answers

**1. What is a Transformer?** A neural architecture using attention, feed-forward networks, residual connections and normalization to transform token representations through stacked blocks.

**2. Why can the same token have different contextual embeddings?** Attention incorporates information from permitted surrounding positions, and subsequent learned transformations refine its representation.

**3. Explain Q, K and V.** Queries match keys to calculate relevance weights; values provide the information combined using those weights.

**4. Why scale dot-product attention?** Dividing by the square root of the key dimension helps control score magnitude and avoid excessively saturated softmax distributions.

**5. Why multi-head attention?** Independently learned projections let the model capture diverse relationships simultaneously; their outputs are combined.

**6. Why positional information?** Token identity alone does not capture order. Positional mechanisms help distinguish sequences with identical words in different orders.

**7. What is causal attention?** A mask prevents each position from attending to future positions, enabling autoregressive next-token prediction without future-token leakage.

**8. Self-attention vs cross-attention?** Self-attention derives Q/K/V from one sequence. Encoder-decoder cross-attention derives Q from decoder states and K/V from encoder states.

**9. Encoder vs decoder vs encoder-decoder?** Encoders typically represent input bidirectionally; decoder-only models generate autoregressively; encoder-decoder models condition generated output on a separately encoded input.

**10. Attention vs FFN?** Attention mixes information across positions; the FFN transforms each position independently.

**11. Heads vs layers?** Heads operate in parallel within an attention layer; blocks operate sequentially. Twelve blocks with twelve heads each contain 144 head instances.

**12. What happens when an embedding input is too long?** It may be truncated or rejected. In my MiniLM experiment, 802 tokens became 128 while the embedding stayed 384-dimensional. I would implement token-aware chunking and truncation monitoring.

**13. Why can the maximum position embeddings differ from the actual input limit?** Architectural positional capacity and preprocessing configuration are different. The wrapper may enforce a smaller limit, as our 512 versus 128 example demonstrates.

**14. Does a longer input produce a larger sentence embedding?** No, this model pools token representations into a fixed 384-dimensional vector, subject to input limits.

**15. How would you select an invoice processing model?** Match architecture to the task, then evaluate accuracy, multilingual support, input limits, latency, cost, privacy and deployment constraints on representative data.

**16. How do you estimate model weight memory?** Multiply parameter count by bytes per parameter. Actual runtime memory is larger or otherwise different due to implementation and precision details.

## 10. Completion checkpoint

- [x] Transformer and contextual representations
- [x] QKV and multi-head attention
- [x] Positional information
- [x] Encoder-only, decoder-only and encoder-decoder
- [x] Causal masking and cross-attention
- [x] FFN, residuals, normalization, heads vs layers
- [x] Actual model configuration inspection
- [x] Truncation experiment and production reasoning

Status: LLM-003 complete based on learner explanations and reported local outputs. Experiments were not independently executed by the assistant. These are learning experiments, not production benchmarks.

Next lesson (when requested): LLM-004 — Context Windows and KV Cache. Continue with practical intuition, industry implications and interview preparation; avoid unnecessary mathematical derivations.
