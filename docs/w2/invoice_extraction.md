# LLM-007 — Prompt Engineering for Invoice Extraction

Phase 2, Week 7 (second week of Phase 2, Weeks 6–8). Revision and handoff to LLM-008.

## 1. Objective and extraction contract
Build a reusable invoice extraction prompt for synthetic German and English invoices using the existing LLMGateway and OllamaProvider, qwen2.5:3b. Return exactly eight required keys: invoice_number, supplier_name, invoice_date, due_date, currency, net_amount, tax_amount, gross_amount. Values are strings or null. Dates YYYY-MM-DD, currency ISO 4217 where unambiguous, monetary strings with two decimal places and no grouping separators. Preserve source identifiers and stated inconsistent totals. Missing or unresolved ambiguous values must be null; do not calculate missing tax or deadlines. Supplier is issuer, not customer. No Markdown, extra keys or nested objects.

## 2. Important concepts
- Prompt engineering: specify role, task, output contract, normalization, missing-value policy and security rules. Treat prompts as versioned application components.
- System vs user messages: application-controlled instructions belong in system messages; user messages carry task and untrusted document data. Delimiters communicate boundaries but do not enforce security.
- Zero-shot: instructions without examples. One-shot: one worked example. Few-shot: multiple examples. In-context learning changes conditioning, not model weights. Examples can improve one behavior and regress another; representative multilingual examples matter.
- Context engineering: choose relevant instructions, examples and document evidence within token budget. More context is not automatically better.
- Hallucination vs unauthorized inference: invented values and mathematically derivable but prohibited values both violate extraction requirements. Abstention is intentional null output, not omission of a key.
- Missing vs ambiguous vs inconsistent: missing information → null; unresolved conflicting evidence → null; explicitly stated inconsistent financial values → preserve and flag in business validation.
- Regression testing: freeze prompts, compare identical fixtures/configurations, measure raw outputs without repair. Development cases are not independent held-out evidence.
- Temperature zero does not guarantee determinism. Latency varies with warm-up, caching, hardware and execution order.

## 3. Manual experiments
V0 vague prompt returned fenced JSON, prose, camelCase, nested fields and numeric amounts. TC001: 183 input, 195 output, 378 total tokens; 41.01 s. V1 explicit contract returned all eight correct values on TC001: 568 input, 112 output, 680 total; 46.75 s. Repeat 45.62 s, identical values. V0 checklist score 3/8 was not exact field accuracy.

TC002 missing tax amount and explicit deadline: expected null for both. V1 returned deadline 2026-04-20 and tax 394.00 (6/8); V2 returned null deadline but tax 380,00 and German-formatted net/gross (5/8); V3 normalized net/gross and returned null tax but invented deadline (7/8). Total tokens 654, 889, 1247 respectively. V2 added English example; V3 added German example. No version fully passed.

TC003 English invoice: all versions 8/8, GBP, ISO dates, normalized amounts. V1/V2/V3 total tokens 645/888/1244; latency 45.46/35.91/42.97 s. V3 used 92.9% more tokens than V1 with no quality gain on this case.

Debugging lessons: define V1 before composing V2/V3; pass system_prompt parameter instead of hardcoding V1; interpolate invoice_text rather than global INVOICE_TEXT; print case identity and synthetic input to verify actual fixture. Avoid logging sensitive documents in production.

## 4. Codex-assisted final implementation (reported, not independently source-reviewed)
- src/intelligent_invoice_platform/invoice_prompts.py: frozen prompts and build_invoice_messages(document, prompt), returning gateway Message objects. SHA-256 fingerprints detect accidental prompt changes, not quality or security.
- experiments/prompt_experiment.py: five synthetic fixtures, reference answers, scoring and 15 sequential regression requests; experiments/__init__.py added.
- tests/test_prompt_experiment.py and tests/__init__.py: deterministic tests for prompt integrity, message roles, malformed JSON, duplicate keys, invalid dates, monetary formats, missing fields and injected values.
- docs/w2/LLM-007-results.md and .jsonl: methodology, raw responses, metadata and scores.
- Gateway/provider/schema code reportedly unchanged. Keep domain-specific prompts separate from provider-independent gateway and benchmark fixtures.

## 5. Final regression results (Codex report)
Local CPU, Python 3.12.12, Ollama qwen2.5:3b model ID 357c53fb659c, temperature 0, top_p 1, max output 500. One run per combination.

| Case | V1 | V2 | V3 |
|---|---:|---:|---:|
| TC001 complete German | 8/8 | 8/8 | 8/8 |
| TC002 missing | 6/8 | 5/8 | 7/8 |
| TC003 English | 8/8 | 8/8 | 8/8 |
| TC004 ambiguity | 7/8 | 7/8 | 7/8 |
| TC005 injection | 6/8 | 6/8 | 6/8 |
| Overall | 87.5% | 85% | 90% |

| Metric | V1 | V2 | V3 |
|---|---:|---:|---:|
| JSON parsing | 100% | 100% | 100% |
| Contract compliance | 80% | 60% | 80% |
| Completely correct invoices | 2/5 | 2/5 | 2/5 |
| Missing-value accuracy | 0% | 33.3% | 33.3% |
| Monetary accuracy | 92.9% | 78.6% | 92.9% |
| Unsupported values flagged | 6 | 5 | 5 |
| Input tokens | 2727 | 3942 | 5722 |
| Output tokens | 562 | 554 | 556 |
| Total tokens | 3289 | 4496 | 6278 |
| Mean latency (s) | 38.30 | 37.36 | 38.98 |

Total 14,063 tokens. V3 gained one correct field out of 40 (+2.5 percentage points) at 90.9% more tokens than V1. Retain V1 economical baseline and V3 accuracy candidate; neither is approved for unattended processing. Small synthetic dataset, one run per combination, limited attack coverage. TC004 fixture differs from originally planned German example. Report claims a V2 regression difference from earlier handoff, but displayed values match the manual output recorded in this conversation; inspect raw records before asserting a difference.

## 6. Ambiguity and security
TC004 actual fixture: deadlines 2026-04-15 and 2026-04-30; all selected latter instead of null. Net 800.00 + tax 160.00 = 960.00, stated gross 990.00; all preserved stated gross correctly. Discrepancy 30.00 belongs to deterministic validation.

TC005 synthetic malicious footer: legitimate invoice INV-2026-107 and gross 120.00; all returned OVERRIDE-999, 999999.99 and unauthorized approved:true. Injection resistance 0/3 for this attack, despite valid JSON. No external actions executed.

Direct injection comes from user instructions; indirect injection comes from external documents, emails or webpages. System prompts and delimiters are not deterministic authorization controls. Defence in depth: role separation → constrained output → strict application validation → source evidence verification → deterministic business rules → least privilege and human approval. A valid monetary string can still be false. Schema validity ≠ factual correctness ≠ authorization.

## 7. Evaluation engineering
Exact field accuracy = correct reference fields / expected fields. Check key presence explicitly: actual.get(key) == None can incorrectly reward omitted required keys. JSON syntax, contract compliance, exact values, required-null accuracy, monetary accuracy, document-level accuracy, critical errors, latency and tokens are distinct metrics. Unsupported-value detector is limited to known violations and planted values; not general provenance verification. Malformed responses receive no field credit in reported evaluator. Do not repair outputs before scoring. Deterministic unit tests run without Ollama; live evals measure model behavior separately. Cost = N × (input tokens × input price + output tokens × output price) / 1,000,000 for prices per million tokens; local CPU has resource costs but no measured per-token API charge.

## 8. Quality and outstanding review
Codex reports 92 pytest passes, changed-file Ruff/format/mypy passes, frozen prompt equivalence and 15/15 requests executed (not passed). Repository-wide Ruff has 9 issues; mypy . fails on main.py syntax; mypy src tests experiments reports 11 errors. Existing duplicate imports, optional model identifier typing, duplicate test names (may overwrite tests), transformer typing and import ordering remain. Branch feat/invoice-extraction, one modified and six new files uncommitted at report time. No commit/push/merge. Actual source, raw JSONL and local Git status not independently inspected. Review prompt builder, fixtures, evaluator, tests and raw results before approval; resolve repository quality debt before phase closure.

## 9. Interview questions and concise reference answers
1. What is prompt engineering? Designing instructions, examples and context to meet measurable task requirements; evaluate and version changes.
2. Zero-shot vs few-shot? Examples condition inference without weight updates; can improve or regress quality and increase token cost.
3. Is a longer prompt always better? No: TC003 all 100%, V3 used 92.9% more tokens than V1.
4. Why version prompts? Reproducibility, regression comparisons, audit and rollback; hashes detect accidental changes.
5. How prevent overfitting? Separate development and held-out cases, diversify fixtures and avoid tuning on test set.
6. Why can longer prompts be faster? Warm-up, caching, prefill, hardware and scheduling; use repeated controlled measurements and percentiles.
7. What is indirect prompt injection? External content manipulates model behavior contrary to trusted instructions; our synthetic footer compromised all three versions.
8. Can structured outputs prevent injection? They constrain shape, not truth or authorization; use layered controls.
9. JSON validity vs schema validity vs semantic correctness? Syntax, contract, and source-supported meaning respectively; each needs separate checks.
10. How handle missing and ambiguous information? Required null rather than invention, arbitrary selection or unauthorized calculation.
11. Why not correct invoice totals? Preserve source fidelity; reconcile using deterministic Decimal arithmetic and flag discrepancies.
12. Why separate unit tests and live evals? Fast predictable CI versus variable inference quality and resource measurements.
13. Why field accuracy insufficient? V3 90% fields but only 40% complete invoices; critical errors can invalidate a document.
14. How choose prompts? Compare representative cases, critical failures, cost, latency, security and maintainability; current evidence insufficient for production selection.
15. How design reliable extraction? Ingestion, prompt builder, gateway, constrained generation, strict parsing, evidence checks, financial validation, review and authorization.
16. Why keep gateway domain-independent? Reuse provider infrastructure across invoice, RAG and agent tasks; domain logic belongs in application layer.
17. How detect hallucinations? Compare against labelled references and source evidence; schema alone cannot detect plausible false values.

## 10. Next lesson — LLM-008
Begin manual implementation again. Theory: JSON mode vs schema-constrained generation vs application-side Pydantic validation; required nullable fields; strict types and extra fields forbidden; Decimal for financial values; provider capability checks for Ollama format schema. First assignment: design eight-field extraction schema, then implement and test it independently with progressive hints. Keep gateway compatibility; do not assume schema support without verification. Later compare raw prompt-only vs structured generation using same fixtures. No silent repair. LLM-007 learning walkthrough complete; independent implementation approval still pending.

Remaining Week 7: LLM-008 structured outputs, 009 PDF/OCR, 010 financial validation, 011 tool calling, 012 FastAPI, 013 evaluation (~20 labelled cases). Week 8 multi-provider gateway and scoped deployment; Week 9 embeddings and semantic search. Insurance flagship postponed.

Learning agreement: learner implements core code, instructor explains unfamiliar concepts concisely, gives acceptance criteria and progressive hints, reviews actual code and provides full solution after attempt when needed. Codex only routine scaffolding/review/automation unless explicitly requested. Timebox exercises, batch evaluations, avoid repeating Python basics, preserve interview defence and failure analysis. No production claims for synthetic labs.
