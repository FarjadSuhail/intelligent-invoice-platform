# LLM-002 — Embeddings: Revision and Interview Guide

**Phase 2 · Week 6 · Intelligent Invoice Processing Platform**

Status: foundational lesson completed through local experiments and interview discussion. Results below are learner-reported measurements, not independently rerun. Comprehensive retrieval evaluation is deferred to the RAG phase.

## 1. Core concepts

- **Embedding:** a learned numerical vector representing properties of an input. Semantic embeddings aim to place related inputs near one another in a learned vector space.
- **Tokenization:** converts text into discrete token IDs. Unlike embeddings, token IDs are not semantic coordinates.
- **Token embedding:** vector associated with an individual token; transformer layers produce contextual token representations.
- **Sentence/document embedding:** fixed-size vector representing an input sequence, within the model's supported input length.
- **Dimensions:** number of numerical coordinates in a vector. Individual coordinates do not generally have a simple human-readable meaning.
- **Embedding matrix:** for 1,000 inputs and 384 dimensions, shape `(1000, 384)` and 384,000 numerical values. Different input lengths do not change output dimensions for the same model configuration.
- **Inference:** using trained model weights to process new inputs, without training the model again.

## 2. What happens inside SentenceTransformer.encode()?

`model.encode(text)` performs the entire embedding inference pipeline, unlike `tiktoken`'s `encoding.encode(text)`, which returns token IDs.

```text
Raw text
  -> Tokenizer (input IDs, attention mask)
  -> Initial token embeddings and positional information
  -> Pretrained transformer (contextual token representations)
  -> Pooling (one vector per input)
  -> Optional normalization
  -> Final sentence embedding
```

Our MiniLM model uses mean pooling: it averages contextual token representations, excluding padding using the attention mask. Other models may use different pooling methods. Long inputs may be truncated; fixed output dimensions do not imply unlimited input length.

```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer(
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)
text = "The invoice has not been paid."
embedding = model.encode(text)
print(model)                    # Inspect modules
print(model.tokenize([text]))   # Inspect tokenizer inputs
print(embedding.shape)          # (384,)
```

Actual learner output: NumPy ndarray, shape `(384,)`, first values `0.17940179, 0.19156832, -0.10097094, -0.37021387`.

**Software engineering connection:** abstraction hides tokenization, tensor operations, inference and pooling behind a simple interface. Our LLM gateway should similarly hide provider-specific complexity.

## 3. Cosine similarity

Cosine similarity measures the direction of two nonzero vectors, not their magnitude.

$$\operatorname{cosine}(A,B)=\frac{A\cdot B}{\|A\|\|B\|}$$

The dot product multiplies corresponding coordinates and sums them. The magnitude is the square root of the sum of squared coordinates. No manual mathematical derivation is needed for routine library usage.

| Angle | Similarity | Geometric interpretation |
|---|---:|---|
| 0° | 1 | Same direction |
| 90° | 0 | Orthogonal |
| 180° | -1 | Opposite direction |

Example: `[1, 2]` and `[3, 6]` have similarity 1; `[1, 2]` and `[-1, -2]` have similarity -1. Positive scaling does not change cosine similarity. Zero vectors make the mathematical formula undefined. A negative score does not necessarily mean linguistic contradiction; a score of 0.9 is not a 90% probability of matching.

**Normalization:** scaling nonzero vectors to unit length. For unit vectors, dot product equals cosine similarity. Cosine distance is commonly defined as `1 - cosine_similarity`; check the database/library convention.

## 4. Practical experiment and reproducible code

Install from project root: `uv add sentence-transformers`. Run `uv run python experiments/embedding_experiment.py`. Initial model downloads require internet; subsequent inference can run locally with cached weights. CPU is sufficient for this small experiment.

```python
from sentence_transformers import SentenceTransformer

sentences = [
    "The invoice has not been paid.",
    "The payment is still outstanding.",
    "The invoice has been paid.",
    "Die Rechnung wurde noch nicht bezahlt.",
    "The weather in Berlin is sunny.",
]

for model_name in [
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "intfloat/multilingual-e5-base",
]:
    model = SentenceTransformer(model_name)
    is_e5 = model_name.startswith("intfloat/")
    inputs = [f"query: {s}" for s in sentences] if is_e5 else sentences
    embeddings = model.encode(inputs, normalize_embeddings=is_e5)
    similarities = model.similarity(embeddings, embeddings)
    print(model_name, embeddings.shape)
    for i, label in enumerate("BCDE", start=1):
        print(f"A vs {label}: {similarities[0, i].item()}")
```

This consolidates the two lesson scripts; it has not been executed here. E5 uses `query: ` for symmetric similarity tasks; for asymmetric retrieval follow its model-specific `query: ` and `passage: ` conventions. `.item()` converts a single-element tensor to a Python scalar. The similarity matrix is 5 × 5, symmetric for cosine similarity, with diagonal approximately 1 for nonzero vectors.

### Actual measured results

| Comparison | Meaning relative to A | MiniLM | E5 Base |
|---|---|---:|---:|
| A vs B | Paraphrase | 0.362043 | 0.862825 |
| A vs C | Contradiction | 0.609426 | 0.919503 |
| A vs D | German translation | 0.679270 | 0.905336 |
| A vs E | Unrelated weather | -0.056677 | 0.720576 |

Expected ranking for equivalent meaning: D/B above C above E. Actual MiniLM ranking: D > C > B > E. E5 ranking: C > D > B > E.

### Findings

- Both models retrieved the German translation above unrelated weather.
- Both ranked a contradictory statement above the English paraphrase. Shared vocabulary and topic may contribute; the scores alone cannot establish the exact internal cause.
- Semantic relatedness is not logical equivalence. Negation, numerical changes and status changes can matter greatly to business decisions.
- E5 produced higher scores in this experiment; its training configuration is known to yield relatively high cosine scores. Higher scores across different models do not establish better accuracy.
- Four comparisons are a demonstration, not a sufficient production benchmark or proof of general model superiority.

## 5. Model selection and storage

| Property | Multilingual MiniLM | Multilingual E5 Base | OpenAI text-embedding-3-small |
|---|---|---|---|
| Default dimensions | 384 | 768 | 1536 |
| Input limit (lesson configuration) | 128 tokens | 512 tokens | 8191 tokens |
| Local execution | Yes | Yes | No |
| Multilingual | Yes | Yes | Yes |
| Paid API required | No | No | Yes |

These are lesson reference specifications, not independently reverified current service limits. Check model cards, licenses and deployment constraints before production use.

For confidential German/English documents that must stay on-premises, shortlist both local models and exclude the external API under that strict requirement. Local models still incur infrastructure costs. Evaluate quality, latency, throughput, memory, input length, privacy, licensing and operational complexity.

Raw storage = number of vectors × dimensions × bytes per value. With one million vectors and float32 (4 bytes): MiniLM = 1.536 GB; E5 = 3.072 GB (decimal GB). Excludes indexes, metadata, replication and chunking. One document may require multiple vectors.

## 6. Threshold calibration and evaluation

A similarity threshold accepts a candidate when its score meets or exceeds the cutoff. It is not a universal confidence probability.

At E5 threshold 0.85, B and D are true positives, C is a false positive, E is a true negative, assuming equivalent meaning is the target. No single threshold can perfectly classify these four comparisons because C ranks highest.

| Term | Definition |
|---|---|
| True positive | Correctly accepted match |
| False positive | Incorrectly accepted match |
| True negative | Correctly rejected match |
| False negative | Incorrectly rejected match |
| Threshold calibration | Selecting a cutoff using representative labeled validation data |

For production, define the task and error costs, create representative labeled data (including hard negatives and multilingual examples), tune on validation data and evaluate on a separate test set. Measure retrieval quality, latency and resource usage. Do not select thresholds merely because they sound reasonable. Precision, recall and retrieval ranking metrics will be studied in the RAG phase.

## 7. Embedding compatibility and migration

Equal dimensions do not guarantee a shared vector space. Different models learn different coordinate systems. Comparing vectors from unrelated models may execute without errors while producing meaningless semantic scores. Use the same model/revision and compatible preprocessing for queries and documents, or explicitly aligned encoders trained to share a space.

Track metadata: document ID, model identifier, pinned revision, dimensions, normalization, preprocessing/chunking version. A model change generally requires regenerating document embeddings, building a compatible index, recalibrating thresholds, evaluating the new system and maintaining a rollback path. Never silently mix incompatible vectors in one index.

## 8. Application to the invoice platform

Use embeddings for candidate duplicate retrieval, similar historical documents and semantic search. Do not use similarity alone to approve invoices, infer payment status or establish duplicate identity.

```text
Incoming invoice -> candidate retrieval -> deterministic verification
                 -> decision or human review for uncertain/high-risk cases
```

Verify supplier identity, invoice number, amount, currency, dates and authoritative payment records. Human-in-the-loop (HITL) review handles ambiguous cases; it need not be mandatory for every routine case. Keep synthetic data in the portfolio project. Do not claim production accuracy based on this small experiment.

## 9. Important interview questions and answers

**1. What is an embedding?** A learned numerical vector representing characteristics of an input, enabling similarity comparisons and retrieval.

**2. How is an embedding different from a token ID?** A token ID is a discrete vocabulary index; an embedding is a learned continuous numerical representation. Tokenization alone does not generate sentence embeddings.

**3. What happens inside `SentenceTransformer.encode()`?** Tokenization, transformer inference, pooling and optional normalization produce a fixed-dimensional sentence vector. It is inference, not retraining.

**4. What is mean pooling?** Averaging contextual token vectors while excluding padding, producing one vector per input.

**5. Does input length change embedding dimensions?** No, for the same model and output configuration. It may affect computation and truncation.

**6. What is cosine similarity?** A normalized dot product measuring direction between nonzero vectors, ranging from -1 to 1 mathematically. It is invariant to positive scaling.

**7. Why normalize embeddings?** Unit-length vectors allow dot product to equal cosine similarity, which can simplify retrieval. Follow the index metric and model configuration.

**8. Does a high cosine score guarantee equivalent meaning?** No. In my experiment MiniLM scored contradictory statements 0.6094 and a paraphrase only 0.3620. I would use candidate retrieval followed by deterministic verification and human review when necessary.

**9. What are cross-lingual embeddings?** Representations enabling related text in different languages to be compared in a shared learned space. Our English/German translation scored 0.6793 with MiniLM and 0.9053 with E5.

**10. Why did E5 score unrelated text 0.7206?** Models can have different score distributions due to their training and representation geometry. A raw score is not calibrated confidence; evaluate ranking and task-specific thresholds.

**11. Would you keep a MiniLM threshold of 0.7 when migrating to E5?** No. I would recalibrate using labeled validation data and evaluate on held-out data before deployment. E5 accepted all four examples at 0.7 in this experiment.

**12. Can threshold tuning eliminate every false positive?** No. E5 ranked a contradiction highest, so no cutoff can retain the true matches while rejecting that contradiction. Additional verification is needed.

**13. Can different models with the same dimensions share a vector index?** Generally no. Their learned coordinate systems need not align. Use compatible encoders, even if numerical comparison is technically possible.

**14. How would you migrate embedding models?** Version the new model and preprocessing, re-embed documents, rebuild the index, recalibrate, benchmark, validate and retain a rollback option.

**15. Which model would you select for confidential multilingual documents?** Shortlist MiniLM and E5 because both support local multilingual inference. Compare representative retrieval quality, latency, storage and cost. Exclude an external API if data must remain entirely on-premises.

**16. Are more dimensions always better?** No. They increase raw storage and may increase computation, but quality depends on training, architecture and task fit. Benchmark instead of assuming.

**17. How much storage do one million 768-dimensional float32 vectors require?** 3.072 GB raw, excluding indexes and other overhead.

**18. How would you use embeddings safely in invoice processing?** Retrieve potential matches, then verify authoritative structured fields and business rules. Escalate ambiguous or high-risk cases for review rather than treating similarity as a final decision.

**19. How do you evaluate an embedding model?** Use a labeled representative dataset, compare retrieval rankings and error rates, calibrate thresholds on validation data, test on held-out data and measure latency and resource use.

**20. What is the difference between semantic and lexical similarity?** Semantic similarity concerns meaning or relatedness; lexical similarity concerns shared words or textual patterns. Neither guarantees factual equivalence.

## 10. Final revision checklist

- Explain token IDs vs token embeddings vs sentence embeddings.
- Explain fixed dimensions, batch shapes, cosine similarity and normalization.
- Describe inference and pooling without needing manual vector calculations.
- Explain the actual MiniLM/E5 results and their limitations.
- Defend local model selection with privacy, quality and cost trade-offs.
- Explain thresholds, false positives, model compatibility and migration.
- Explain where deterministic validation and HITL belong in the invoice platform.

**Next lesson:** LLM-003 — Transformer Architecture and Self-Attention. Focus on contextual representations, attention intuition, architecture and interview preparation; avoid unnecessary mathematical derivations.
