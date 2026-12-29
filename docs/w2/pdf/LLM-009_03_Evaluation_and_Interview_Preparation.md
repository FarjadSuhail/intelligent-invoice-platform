# LLM-009 — Evaluation, interview preparation and handoff

Week 7 · Intelligent Invoice Platform · Revision 3 of 3

## Observed experiment: TC-001

The learner supplied this actual extraction output before and after introducing the three validation layers:

```text
--- Page 1 ---
RECHNUNG

Rechnungsnummer: RE-2026-042
Rechnungsdatum: 15.03.2026
Fälligkeitsdatum: 14.04.2026

Lieferant:
Muster GmbH
Berlin, Deutschland

Kunde:
Beispiel AG
München, Deutschland

Beschreibung: IT-Beratungsleistungen

Nettobetrag: 1.000,00 EUR
MwSt. (19 %): 190,00 EUR
Gesamtbetrag: 1.190,00 EUR
```

The observed text preserves the invoice information, German characters, monetary separators, reading order for this simple fixture and page marker. Multipage extraction was not tested. A further regression after exception translation was requested but no separate output was supplied.

## End-to-end result

The learner reported receiving the response from the complete PDF-to-invoice experiment. The actual final JSON was not pasted, so the following is the expected reference, not a recorded model response:

```json
{
    "invoice_number": "RE-2026-042",
    "supplier_name": "Muster GmbH",
    "invoice_date": "2026-03-15",
    "due_date": "2026-04-14",
    "currency": "EUR",
    "net_amount": "1000.00",
    "tax_amount": "190.00",
    "gross_amount": "1190.00"
}
```

Do not claim measured 8/8 accuracy, latency, token usage or a full test pass for this experiment. Earlier LLM-008 measurements were text-input experiments and must not be presented as PDF measurements. No independent repository inspection was performed for this lesson.

## Acceptance and completion status

| Requirement | Status |
|---|---|
| FR-009-01 local PDF path | Implemented and exercised |
| FR-009-02 extract every page | Implemented; single page exercised |
| FR-009-03 preserve page order and boundaries | Single page verified; multipage pending |
| FR-009-04 missing, invalid, unreadable files | Implemented checks; negative tests pending |
| FR-009-05 insufficient text detection | Implemented heuristic; tests pending |
| FR-009-06 integrate existing LLM pipeline | Learner reports successful response |
| FR-009-07 independent tests | Pending |

Core learning scope complete by learner decision. OCR and vision deferred. Automated test coverage and formal engineering sign-off remain open; the prototype is not production-ready.

## Recommended deterministic test plan

Create `tests/test_document_ingestion.py` and `tests/test_invoice_service.py`. Use pytest tmp_path and monkeypatch where appropriate. Generate synthetic fixtures programmatically; no real customer data. Test expected exception types, not only that something fails.

| Test | Expected outcome |
|---|---|
| Valid one-page PDF | Source text and marker preserved |
| Two-page PDF | Both texts and markers in order |
| Uppercase .PDF extension | Accepted |
| Missing path or directory | InvalidDocumentError |
| Existing non-PDF extension | InvalidDocumentError |
| Renamed non-PDF content | InvalidDocumentError if opened as another format, otherwise DocumentReadError on parse failure |
| Empty/corrupt PDF | DocumentReadError when parser raises FileDataError |
| Oversize file | DocumentTooLargeError |
| Exactly maximum file size | Filesystem size check accepts |
| Too many pages | DocumentTooLargeError |
| Password-required PDF | InvalidDocumentError |
| Blank/image-only page | InsufficientTextError |
| Text length 19 vs 20 | Reject 19, accept 20 |
| Mixed digital and blank pages | Reject with offending page number |
| Simulated OSError | DocumentReadError with original cause |
| Valid mock gateway response | Typed InvoiceExtraction; request contains schema and V1 messages |
| Invalid mock gateway JSON | Pydantic ValidationError propagates |
| Ingestion failure | Gateway not called |
| Provider failure | Propagates without fabricated result |

Separate deterministic unit tests from live LLM evaluation. A live evaluation measures JSON parsing, schema validity, exact reference-field accuracy, missing-value accuracy, unsupported values, latency and tokens. Use held-out documents in LLM-013, not just the development fixture. Test layout variation, multipage, English/German formats, ambiguous values and embedded instructions.

Suggested commands (test files must first be implemented):

```powershell
uv run pytest tests/test_document_ingestion.py tests/test_invoice_service.py -v
uv run ruff check src/intelligent_invoice_platform/document_ingestion.py src/intelligent_invoice_platform/invoice_service.py
uv run ruff format --check src/intelligent_invoice_platform/document_ingestion.py src/intelligent_invoice_platform/invoice_service.py
uv run mypy src/intelligent_invoice_platform/document_ingestion.py src/intelligent_invoice_platform/invoice_service.py
uv run pytest -q
```

## Interview questions and answers

### PDF and ingestion

1. **Why can PDF text extraction return the wrong reading order?** PDF stores visual positioning and content streams; logical order may differ, especially in columns and tables. Spatial sorting is heuristic.
2. **Why might a scanned PDF have no extractable text?** Its pages may contain images rather than text objects. A searchable scan may instead have an OCR text layer.
3. **Why use direct text extraction before vision?** For digital PDFs it is typically cheaper, faster and more deterministic. Vision is useful when text or layout cannot be reliably recovered.
4. **Why preserve page boundaries?** Source traceability, debugging, citations and later document chunking.
5. **Why not normalize money during ingestion?** Preserve evidence and keep normalization separate from document parsing.
6. **Why use Path?** Explicit filesystem-oriented contract and convenient path, suffix and size operations.
7. **Why use a context manager?** Deterministic resource cleanup even on exceptions.
8. **What does enumerate do?** Returns index and item together; start=1 produces human-readable page numbers.
9. **Why accumulate strings then join?** Avoid repeated immutable string concatenation and keep page formatting clear.

### Defensive engineering

10. **What is fail-fast?** Reject known invalid conditions early before unnecessary work.
11. **Is a PDF extension sufficient?** No; parse and inspect actual format, and still treat content as untrusted.
12. **Why separate file and document validation?** They operate on different information; inspect the opened document without opening it twice.
13. **What is the single responsibility principle here?** Keep focused reasons for change: filesystem checks, document checks, text quality and orchestration.
14. **Does a 20-character threshold detect scans reliably?** No. It is an insufficient-text heuristic with false positives and negatives.
15. **Why impose file and page limits?** Reduce resource abuse and unnecessary processing; they do not fully bound memory or time.
16. **Why use custom exceptions?** Stable application error categories decoupled from library internals.
17. **What is exception translation?** Convert anticipated lower-level failures to application-level exceptions.
18. **Why raise from exc?** Preserve the causal chain for debugging.
19. **Why not catch Exception?** It may hide programming errors or overwrite meaningful custom error categories.
20. **What is a validation/use race?** A file may change between checking and opening; opening once avoids an additional reopen gap but not all races.

### AI application architecture

21. **Composition vs orchestration?** Composition combines reusable components; orchestration coordinates their execution and data flow.
22. **What is dependency injection?** Supply dependencies externally, allowing substitution, reuse and testing.
23. **Why pass the gateway rather than instantiate OllamaProvider inside the service?** Keep provider configuration outside invoice logic and enable mocks and future providers.
24. **Why validate after schema-constrained generation?** Provider constraints are not a substitute for application contracts and custom validators.
25. **Does schema validity imply factual correctness?** No. A fabricated amount can satisfy the schema. Source verification and business rules are separate.
26. **Why use keyword arguments for LLMRequest?** Pydantic BaseModel expects field values by keyword; names clarify intent.
27. **Does async def make PDF extraction nonblocking?** No. Synchronous parsing still blocks the executing thread; offload bounded work when needed.
28. **How do you test an LLM service deterministically?** Inject a mock provider/gateway, assert request contents, test valid and invalid responses and error propagation.
29. **How do you defend against PDF prompt injection?** Treat content as untrusted, constrain output, independently validate, verify evidence and enforce authorization and review. None alone guarantees safety.
30. **What is missing for production?** Negative tests, held-out evaluation, resource isolation, observability, upload security, provider capability checks, financial validation and review.

## Next lesson: LLM-010

Implement deterministic financial business validation using Decimal constructed from validated strings. Check net + tax versus gross, define explicit tolerance and rounding policy, flag missing or inconsistent data, and preserve extracted source values. Never silently correct an invoice or infer a missing field without an explicit policy. Business consistency is not proof of authenticity.

Continue toward LLM-011 tool calling, LLM-012 FastAPI and LLM-013 evaluation. Keep OCR/vision out of the required scope. Maintain learner-first implementation, concise theory, progressive hints and PR-style review. Complete pending deterministic tests before formal application release.
