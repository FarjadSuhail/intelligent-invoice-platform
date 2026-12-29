# Invoice Lens · Intelligent Invoice Platform

Review English and German invoices with a local language model and deterministic financial checks. An invoice can look plausible and still have inconsistent totals. Invoice Lens preserves the amounts on the page and reports the discrepancy separately.

![Invoice Lens displaying the recorded German invoice](docs/screenshots/workspace.png)

[Mobile view](docs/screenshots/mobile.png) · [Architecture](docs/ARCHITECTURE.md) · [Evaluation](docs/EVALUATION.md) · [Deployment](docs/DEPLOYMENT.md)

## Try the samples

The recorded demo runs in the browser without credentials or an inference server. Select a PDF to inspect the actual saved output, download its source or export the result as JSON. Live AI sends the PDF to FastAPI only when you choose **Process invoice**. A failed request never selects a recording automatically.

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
  UI -->|Live multipart PDF| API[FastAPI upload guard]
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
  R --> UI
```

## Live processing

```mermaid
sequenceDiagram
  actor Reviewer
  participant UI as React
  participant API as FastAPI
  participant PDF as PyMuPDF
  participant Model as Gateway
  participant Rules as Validation
  Reviewer->>UI: Select sample or synthetic file
  UI->>API: Upload PDF
  API->>API: Enforce request and file limits
  API->>PDF: Check format, pages and selectable text
  PDF-->>API: Page text
  API->>Model: Build prompt and request eight fields
  Model-->>API: Inference response
  API->>Rules: Parse schema and check dates and totals
  Rules-->>API: Invoice and issues
  API-->>UI: Remove temporary file and return JSON
  UI-->>Reviewer: Render fields and review flag
  Reviewer->>Reviewer: Verify against source and resolve issues
```

## Reliability and fallback

The request path uses the recovered resilience component. Each adapter accepts the same request contract. The local policy allows two primary attempts. An optional installed fallback shares the remaining time. Hosted mode uses one attempt with SDK retries disabled. The outer HTTP deadline also covers upload and extraction.

```mermaid
flowchart TD
  A[Overall gateway deadline] --> B[Primary provider with attempt timeout]
  B --> C{Outcome}
  C -->|Success| D[Return response]
  C -->|Permanent error or quota| E[Terminal error]
  C -->|Model unavailable| F{Fallback configured and time left?}
  C -->|Connection or timeout| G{Attempts and time left?}
  G -->|Yes| H[Capped exponential backoff with jitter]
  H --> B
  G -->|Exhausted| F
  F -->|No| E
  F -->|Yes| I[One fallback attempt with timeout]
  I -->|Success| D
  I -->|Failure| E
  A -.->|Deadline exceeded anywhere| E
```

## Run locally

Use Node 22 LTS, npm, uv and Python 3.12. For the recorded experience only, run the frontend commands and keep **Recorded demo** selected.

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. For live mode, start Ollama with `qwen2.5:3b` installed and run in a second terminal from the repository root.

```powershell
ollama list
uv sync --locked
uv run uvicorn intelligent_invoice_platform.api:app --host 127.0.0.1 --port 8000
```

Select **Live AI** and choose a synthetic file. Development defaults to loopback. Set `VITE_HOSTED=false` for local-only inference disclosure. Set backend variables in the shell before startup, for example `$env:OLLAMA_MODEL="qwen2.5:3b"`. See [.env.example](.env.example) and [frontend/.env.example](frontend/.env.example). Keep all keys on the server.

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

The smoke test needs installed Chrome and free port 4173. Set `BROWSER_CHANNEL=msedge` to use Edge. To include local inference, start the API on port 18713, free port 5173 and set `TEST_LOCAL=1` before running smoke. To replace the recorded fixtures deliberately, run `uv run python -m experiments.record_samples` from the repository root with local Qwen available.

## Evidence and limits

In the [earlier five-document prompt study](docs/w2/LLM-007-results.md), V3 matched 36 of 40 fields and only one of three required nulls. The three current recordings are individual examples with schema-constrained extraction. They cannot establish production accuracy or prompt-injection resistance.

Use only synthetic, non-sensitive text PDFs up to 10 MiB and 50 pages. Scans require OCR, which is outside this project. Uploads use temporary storage. Hosted mode sends extracted text to Groq. Invoice text is untrusted and the invoice route offers no tools. Schema checks and arithmetic cannot prove authenticity, prevent every injection or authorize payments.

## Deployment and next steps

Deploy `frontend/` as a static Vite project with no API URL for a recorded-only demonstration. The optional [Render blueprint](render.yaml) leaves live uploads off. Follow [deployment instructions](docs/DEPLOYMENT.md) before connecting a hosted service. Priorities for future work include broader adversarial fixtures, field-level evidence and stronger isolation for document parsing.
