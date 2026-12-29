# LLM-016 --- Streaming and Cost Management

Week 3, Session 4. Learning scope: theory covered; streaming and cost calculator implementations intentionally skipped. No streaming measurements or live pricing verification performed.

## Streaming fundamentals

Non-streaming returns a complete response; streaming delivers incremental chunks. Chunks are not necessarily tokens. Streaming improves perceived responsiveness, not necessarily total generation time. Async generators use `yield` and are consumed with `async for`; ordinary async functions return a result consumed with `await`. LiteLLM supports asynchronous streaming through `acompletion(..., stream=True)` where supported.

## When to use streaming versus non-streaming (Section 1.6)

  -------------------------------------------------------------------------------------------
  Use case                    Preferred approach      Reason
  --------------------------- ----------------------- ---------------------------------------
  Interactive chatbot         Streaming               Immediate feedback

  AI coding assistant         Streaming               Incremental code generation

  Long-form text generation   Streaming               Improved perceived responsiveness

  Invoice JSON extraction     Non-streaming           Complete JSON required for validation

  Structured classification   Non-streaming           Complete discrete result

  Batch document processing   Usually non-streaming   Simpler orchestration
  -------------------------------------------------------------------------------------------

## Performance and reliability

-   TTFT: time from request to first token; first nonempty text chunk is an approximation.
-   TPOT: average time per output token after the first; approximately (last-token time minus first-token time)/(output tokens minus one), for more than one token.
-   Tokens per second: generation throughput; specify measurement interval.
-   End-to-end latency: total request duration.
-   Before output, bounded retry/fallback may be appropriate. After partial output, report interruption or explicitly restart; avoid duplicate text. Cancellation does not guarantee remote inference stops.
-   Invoice extraction remains non-streaming; validate complete JSON with Pydantic and deterministic business rules.

## Cost estimation

Cost = (input tokens × input price per million + output tokens × output price per million)/1,000,000. Account separately for cached input, reasoning and other billable categories without double counting. Include failed billable attempts and fallback costs.

Illustrative example: 568 input and 112 output tokens at hypothetical \$0.50 and \$2.00 per million respectively gives \$0.000508 per invoice, or \$5.08 per 10,000 invoices with one billable attempt each. Not current vendor pricing.

Local inference avoids per-token API charges but has hardware, electricity, maintenance and idle capacity costs. Compare total cost of ownership.

## Optimization

Shorter prompts, smaller capable models, prompt caching, output limits, routing, bounded retries, response caching and batch inference can reduce costs. Trade-offs include accuracy, truncation, privacy, stale responses, routing complexity and latency. Track cost per request, successful document, tenant, model, retries and budget utilization.

## Earlier invoice prompt experiment

  Prompt           Total tokens (5 invoices)   Exact field accuracy
  -------------- --------------------------- ----------------------
  V1 zero-shot                          3289                  87.5%
  V2 one-shot                           4496                    85%
  V3 two-shot                           6278                    90%

V3 used 90.9% more tokens than V1 for 2.5 percentage points higher accuracy. Small synthetic evaluation; not a general conclusion or a measured monetary cost comparison.

## Interview questions and answers

1.  **Does streaming speed up inference?** Not necessarily; it delivers partial results earlier and improves perceived responsiveness.
2.  **TTFT versus TPOT?** TTFT measures initial delay; TPOT measures average generation time per subsequent token.
3.  **How to handle streaming failures?** Retry before output when eligible; after partial delivery, explicitly restart or report interruption to avoid duplication.
4.  **How to estimate cost?** Apply category-specific token rates, include other charges and billable retries/fallbacks.
5.  **How to reduce enterprise LLM costs?** Optimize prompts, use smaller capable models, cache safely, bound retries and route by task complexity; evaluate quality and cost together.
6.  **Why cost per successful outcome?** Cheap inference can create costly errors and manual review. Measure total processing cost per successful outcome.
7.  **Is local inference free?** No per-token API fee for local Ollama, but hardware, electricity and operations contribute to TCO.

## Completion and limitations

Conceptual learning complete. No new code, no streaming benchmark, no paid API calls and no changes to the invoice pipeline. Next: project finalization and weekly revision.
