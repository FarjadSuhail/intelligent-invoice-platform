# LLM-006 — Inference Benchmark Baseline

## Configuration

- Model: Qwen 2.5 3B
- Provider: Ollama
- Deployment: Local
- Temperature: 0.0
- Maximum output tokens: 200
- Number of requests: 5
- Execution: Sequential
- Dataset: One synthetic German invoice, repeated five times

## Results

| Run | Latency (ms) | Input tokens | Output tokens |
|---|---:|---:|---:|
| 1 | 17093.22 | 82 | 51 |
| 2 | 7015.91 | 82 | 51 |
| 3 | 6704.60 | 82 | 51 |
| 4 | 7794.25 | 82 | 51 |
| 5 | 7166.59 | 82 | 51 |

- Average latency: 9154.91 ms
- Warm average latency: 7170.34 ms
- Minimum latency: 6704.60 ms
- Maximum latency: 17093.22 ms
- Total token consumption: 665
- Observed warm latency reduction: 58.1%

## Findings

- Local inference through the standardized LLM gateway works.
- Subsequent requests were approximately 2.38 times faster than the first request.
- All five responses contained identical generated text.
- The model extracted the requested invoice information but did not enforce the desired output schema.

## Limitations

- Only one model and one synthetic invoice were evaluated.
- Repeated prompts may benefit from prompt caching.
- Model loading duration was not captured.
- Extraction accuracy was not systematically evaluated.
- Concurrent request performance was not measured.
- Results are hardware-dependent and do not establish production performance.

## Next Steps

- Implement structured output enforcement.
- Introduce invoice-specific Pydantic schemas.
- Implement deterministic business validation.
- Evaluate extraction accuracy on a labeled invoice dataset.
- Compare local and cloud providers.