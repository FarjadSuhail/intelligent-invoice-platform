# LLM-012 — Minimal FastAPI integration

Expose the existing local invoice pipeline through two HTTP operations. FastAPI accepts a multipart upload, copies it to a generated temporary file and calls `process_invoice()`. The service extracts text, sends a schema-constrained request through `LLMGateway` and `OllamaProvider`, then validates the extracted invoice.

## Run from the repository root

```powershell
uv sync --locked
$env:OLLAMA_MODEL = "qwen2.5:3b"  # Optional, already the default
uv run uvicorn intelligent_invoice_platform.api:app --host 127.0.0.1 --port 8000
```

In another PowerShell window with local Ollama running, use

```powershell
curl.exe http://127.0.0.1:8000/health
curl.exe -F "file=@tests/fixtures/invoices/TC-001.pdf;type=application/pdf" http://127.0.0.1:8000/invoices/process
```

## Contracts and implementation

- `GET /health` returns 200 and `{"status":"ok"}` without contacting Ollama.
- `POST /invoices/process` accepts a single multipart `file` and returns `InvoiceProcessingResult`. Financial issues produce 200 with `validation.requires_review=true`. The server chooses the model at import time.
- HTTP errors use a safe detail message. Unsupported extension returns 415, empty or invalid PDF 400, excessive size or pages 413, and insufficient text 422. Provider or extraction errors return 502, unavailable provider or model 503, timeout 504 and unexpected errors 500.

| Changed files | Purpose |
|---|---|
| `pyproject.toml`, `uv.lock` | Add FastAPI, Uvicorn and python-multipart. Reuse HTTPX. |
| `src/intelligent_invoice_platform/api.py` | Routes, errors and offloaded 64 KiB copies. The generated filename is independent of the client path. Context exit removes the file. |
| `src/intelligent_invoice_platform/invoice_service.py` | Serialize PDF extraction on one thread while keeping model calls asynchronous. |
| `src/intelligent_invoice_platform/document_ingestion.py` | Open size-checked bytes so malformed PDFs cannot leave PyMuPDF holding the Windows file handle. |
| `tests/test_api.py` | Exercise both routes, review findings, upload errors, provider failure and cleanup offline. |
| `docs/w2/LLM-012_Minimal_FastAPI_Integration.md` | Record the contract and verification. |

## Verification

Local Uvicorn on port 18712 returned 200 for health and Swagger UI at `/docs`. The synthetic TC-001 upload with local `qwen2.5:3b` returned **200** with the following body. The verification server was stopped.

```json
{
  "invoice": {
    "invoice_number": "RE-2026-042",
    "supplier_name": "Muster GmbH",
    "invoice_date": "2026-03-15",
    "due_date": "2026-04-14",
    "currency": "EUR",
    "net_amount": "1000.00",
    "tax_amount": "190.00",
    "gross_amount": "1190.00"
  },
  "validation": {"issues": [], "requires_review": false}
}
```

Baseline pytest passed 132 tests. After implementation, `pytest -p no:cacheprovider -q tests/test_api.py` passed 8 and the full suite passed 140. Ruff formatting, Ruff lint and mypy passed on all four changed Python files.

## Limitations

Multipart parsing may spool the request before the application enforces its 10 MiB copy limit. Parsing uses up to 10 MiB of input bytes plus parser memory. Documents must have at most 50 pages and at least 20 stripped text characters per page. There is no OCR. Each request waits for local inference.

## Interview review

1. **Why check more than the extension?** A client can rename arbitrary bytes and supply any MIME type. PyMuPDF checks the document itself.
2. **Why use a thread?** Synchronous PDF parsing would otherwise block the event loop.
3. **Why return 200 for a totals mismatch?** Processing succeeded and the validation result tells the caller what needs review.
4. **Why generate a filename?** Client paths cannot redirect writes or overwrite another upload.
5. **What does health prove?** The application can respond. Model availability is checked during inference.
