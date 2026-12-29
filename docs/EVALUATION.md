# Evaluation

## Recorded examples

`uv run python -m experiments.record_samples` created three selectable-text PDFs with PyMuPDF. Each was passed through `process_invoice` with the native Ollama gateway, `qwen2.5:3b`, temperature zero, the V1 prompt and the invoice schema. The recordings include UTC time, provider, model and the SHA-256 of the corresponding PDF. They contain the returned fields and validation without manual corrections.

| Sample | Intended behavior | Recorded behavior |
|---|---|---|
| [A](../frontend/public/samples/a.json) | German date and decimal normalization | Muster GmbH, RE-2026-042, 2026-03-15 to 2026-04-14, EUR 1000.00 + 190.00, gross 1190.00. No issues. |
| [B](../frontend/public/samples/b.json) | Preserve the inconsistent total | Gross 1250.00 retained. GROSS_MISMATCH reports 60.00 against expected 1190.00. |
| [C](../frontend/public/samples/c.json) | Leave due date and tax absent | Both null. MISSING_FIELD and INCOMPLETE_TOTALS require review. |

All three responses passed the extraction model. B demonstrates that a schema-valid extraction can faithfully reproduce a financially inconsistent document. C's gross and net could suggest a tax amount, but the document never states it. The tests verify each PDF digest and recompute business findings. They do not rerun inference or establish performance across other suppliers.

## Earlier prompt-only study

The [frozen five-document study](w2/LLM-007-results.md) evaluated three prompts once each. Every run parsed as JSON. Correct keys, types and formats occurred in 4/5, 3/5 and 4/5 cases for V1, V2 and V3. Exact field matches were 35/40, 34/40 and 36/40. Required nulls were recovered in 0/3, 1/3 and 1/3 positions. All three scored 6/8 on the injected-footer case. The results show why valid JSON alone is insufficient. Neither that case nor the new recordings establish resistance to prompt injection.

The earlier study and the current three demonstrations use different documents and constraints. No controlled improvement claim, production accuracy estimate or hosted benchmark follows from these runs.
