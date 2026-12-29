# Invoice Lens · Intelligent Invoice Platform

**[Open the live Invoice Lens demo](https://swift-khaki-s43vgfm.tmp.now/)**

Review English and German invoices with a local language model and deterministic financial checks. An invoice can look plausible and still have inconsistent totals. Invoice Lens preserves the amounts on the page and reports the discrepancy separately.

![Invoice Lens displaying the recorded German invoice](docs/screenshots/workspace.png)

[Mobile view](docs/screenshots/mobile.png) · [Architecture](docs/ARCHITECTURE.md) · [Evaluation](docs/EVALUATION.md) · [Deployment](docs/DEPLOYMENT.md)

## Try the samples

The recorded demo runs in the browser without credentials or an inference server. Select a PDF to inspect the actual saved output, download its source or export the result as JSON.

| Synthetic PDF | Observation from local Qwen |
|---|---|
| [German invoice](frontend/public/samples/a.pdf) | RE-2026-042, net 1000.00, VAT 190.00, gross 1190.00 EUR. No issues detected. |
| [Financial discrepancy](frontend/public/samples/b.pdf) | The extracted gross remains 1250.00. The validator reports a 60.00 difference. |
| [Missing information](frontend/public/samples/c.pdf) | Both due date and tax remain null. The reviewer sees two warnings. |

## System architecture

React, TypeScript, Vite and Tailwind provide the review interface. Python 3.12 handles the document and inference pipeline. No database or application account is required.

```mermaid
flowchart TD
  UI[React workspace] -->|Recorded| Files[Static PDFs and JSON]
  Client[Separate API client] -->|Multipart PDF| API[FastAPI upload guard]
  API --> Service[Invoice service]
  Service --> PDF[PyMuPDF ingestion]
  PDF --> Prompt[Prompt and JSON schema]
  Prompt --> GW[Resilient gateway and LLMGateway]
  GW -->|Local default| O[Ollama and Qwen]
  GW -.->|Hosted opt-in| L[LiteLLM and Groq]
  O --> Data[Structured extraction]
  L --> Data
  Data --> P[Pydantic validation]
  P --> V[Decimal and business rules]
  V --> R[InvoiceProcessingResult]
  R --> Client
```

### How the gateway selects a provider

![ResilientLLMGateway wraps LLMGateway, which uses the same provider interface for Ollama, LiteLLM and simulated tests.](docs/diagrams/provider-stack.svg)

The invoice service uses the same interface for local Ollama and hosted inference through LiteLLM. The [resilience experiment](experiments/resilience_experiment.py) substitutes a simulated provider to reproduce failures without calling a model.

### What the latency numbers mean

![Time to first token runs from the request to the first token. Generation continues until the response is complete. End-to-end latency spans both intervals.](docs/diagrams/token-latency.svg)

Time to first token (TTFT) measures how long a user waits for output to begin. The invoice API waits for the complete response before validating it, so it does not report TTFT separately. The experiment below measures elapsed time across all attempts and waits.

### When should the gateway retry?

A lost connection might recover on the next attempt. Asking the same server for a model it doesn't have will fail again.

| Simulated condition | Primary calls | Fallback calls | Outcome | Elapsed |
|---|---:|---:|---|---:|
| Connection failed once | 2 | 0 | Primary recovered | 106 ms |
| Connection stayed down | 3 | 1 | Fallback succeeded | 316 ms |
| Model unavailable | 1 | 1 | Fallback succeeded | 1 ms |
| Invalid request | 1 | 0 | Returned the error | 5 ms |
| Five-second delay with a 200 ms deadline | 1 | 0 | Timed out | 212 ms |

These times come from one run with jitter disabled. They include the configured waits of 100 ms and 200 ms. The deadline covers the entire request, so once it expired there was no time left for fallback. Run `uv run python -m experiments.resilience_experiment` to reproduce the cases.

The separate [invoice API](src/intelligent_invoice_platform/api.py) uses a smaller retry budget. Native Ollama gets up to two primary attempts of 80 seconds within 165 seconds overall. The optional hosted LiteLLM path gets one 60-second attempt with SDK retries disabled to avoid duplicate calls. Browsing the sample dashboard makes no inference requests.

## Run locally

Use Node 22 LTS, npm, uv and Python 3.12. The sample dashboard runs independently of the API.

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. For separate API testing, start Ollama with `qwen2.5:3b` installed and run in a second terminal from the repository root.

```powershell
ollama list
uv sync --locked
uv run uvicorn intelligent_invoice_platform.api:app --host 127.0.0.1 --port 8000
```

Use Swagger or the request below to test the separate backend. See [.env.example](.env.example) for server settings.

### REST API

```powershell
curl.exe http://127.0.0.1:8000/health
curl.exe -F "file=@frontend/public/samples/b.pdf" http://127.0.0.1:8000/invoices/process
```

Health reports application liveness. Processing returns `invoice` and `validation`. Review findings return HTTP 200 with `requires_review=true`. Invalid documents, limits and inference failures have separate error statuses. See http://127.0.0.1:8000/docs.

## Repository and checks

| Path | Responsibility |
|---|---|
| `src/intelligent_invoice_platform/` | API, PDF ingestion, prompts, extraction and validation |
| `src/intelligent_invoice_platform/gateway/` | Provider adapters, contracts and resilience |
| `frontend/` | Dashboard, typed fetch client, samples and browser checks |
| `tests/` | Offline regression tests and synthetic fixtures |
| `experiments/`, `docs/w*/` | Learning history including tool calling, prompts and evaluation |

```powershell
uv run pytest -q
cd frontend
npm run lint
npm run build
npm run smoke
```

The smoke test needs installed Chrome and free port 4173. Set `BROWSER_CHANNEL=msedge` to use Edge. To replace the recorded fixtures deliberately, run `uv run python -m experiments.record_samples` from the repository root with local Qwen available.

## Evidence and limits

In the [earlier five-document prompt study](docs/w2/LLM-007-results.md), V3 matched 36 of 40 fields and only one of three required nulls. The three current recordings are individual examples with schema-constrained extraction. They cannot establish production accuracy or prompt-injection resistance.

Use only synthetic, non-sensitive text PDFs up to 10 MiB and 50 pages. Scans require OCR, which is outside this project. Uploads use temporary storage. Hosted mode sends extracted text to Groq. Invoice text is untrusted and the invoice route offers no tools. Schema checks and arithmetic cannot prove authenticity, prevent every injection or authorize payments.

## Deployment and next steps

Deploy `frontend/` as a static Vite project with no API URL for a recorded-only demonstration. The optional [Render blueprint](render.yaml) leaves live uploads off. Follow [deployment instructions](docs/DEPLOYMENT.md) before connecting a hosted service. Priorities for future work include broader adversarial fixtures, field-level evidence and stronger isolation for document parsing.
