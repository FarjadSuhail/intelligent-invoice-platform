# LLM-006 --- Inference Benchmark Baseline

## Configuration

-   Model: qwen2.5:3b; provider: Ollama; local Windows environment.
-   Temperature 0.0; max output tokens 200; five sequential requests.
-   One synthetic German invoice repeated; same request configuration.
-   Client latency measured with perf_counter around SDK chat.
-   Hardware specifications and installed SDK version not recorded. Model unload was instructed but not independently confirmed.

## Actual results (learner terminal output)

  Run     Latency (ms)   Input   Output   Total
  ----- -------------- ------- -------- -------
  1           17093.22      82       51     133
  2            7015.91      82       51     133
  3            6704.60      82       51     133
  4            7794.25      82       51     133
  5            7166.59      82       51     133

Reported average 9154.91 ms; subsequent average 7170.34 ms; minimum 6704.60 ms; maximum 17093.22 ms. Total 665 tokens (410 input, 255 output). Subsequent average 58.1% lower than first, or 2.38x speedup. Recalculating from rounded per-run values gives the same reported averages to two decimals.

All five responses were identical, including Markdown JSON fences:

``` json
{
  "invoiceNumber": "RE-2026-042",
  "supplier": "Muster GmbH",
  "totalAmount": "1190",
  "currency": "EUR"
}
```

Correct extracted values but undesired camelCase keys, string amount and Markdown wrapping. No formal schema-validity or extraction-accuracy benchmark was run.

## Earlier raw SDK experiment (separate prompt)

39 input tokens, 33 output tokens. Server total 16.2821317 s; loading 10.0104693 s; prompt processing 1.6099 s; generation 4.61819 s. Generation throughput 7.15 tokens/s; loading approximately 61.5% of server duration. A later successful standardized response for the same explanation prompt reported client latency 4962.0381 ms. Do not directly compare server and client timing as identical metrics.

## Reproduction

Run `ollama stop qwen2.5:3b`, verify with `ollama ps`, then `uv run python experiments/inference_benchmark.py`. The script constructs LLMGateway(OllamaProvider()), sends the same LLMRequest five times sequentially, records response.latency_ms and usage, and prints mean/min/max/first/subsequent mean. Use synthetic data only.

## Limitations and next steps

First request is a cold-start candidate; no load_duration captured for these five runs. Repeated prompts may benefit from prompt caching. Five runs, one invoice and one model cannot establish production performance or determinism. No concurrency, tail latency, cost comparison or systematic accuracy measurements. Next record model revision, hardware, runtime settings, loading and generation durations; use diverse labeled invoices, separate cold/warm runs, schema validity and field accuracy. Do not claim the 58.1% reduction generalizes to other workloads.
