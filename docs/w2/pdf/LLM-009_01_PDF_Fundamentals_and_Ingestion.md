# LLM-009 — PDF fundamentals and document ingestion

Week 7 · Intelligent Invoice Platform · Revision 1 of 3

## Scope and requirements

Accept local digitally generated PDF invoices, extract every page in order, preserve page boundaries and source text, reject invalid inputs and flag insufficient text. Integrate with the existing structured invoice pipeline. OCR and vision implementation are deferred by learner choice. Synthetic documents only.

## PDF fundamentals

PDF describes visual appearance, not necessarily logical reading order. Text objects, fonts, coordinates, images and vector graphics may be stored in an order different from what a reader sees. Digital PDFs have extractable text; image-only scans do not; hybrid/searchable scans may have imperfect OCR text layers. Columns and tables can lose relationships when flattened. Successful extraction is not proof of correct reading order or complete content.

| Library | Purpose |
|---|---|
| pypdf | Pure Python PDF processing |
| PyMuPDF | Text, coordinates, page rendering and inspection |
| pdfplumber | Layout and table extraction |
| Docling | Advanced document conversion; revisit during RAG |
| Tesseract | OCR; deferred |

Chosen PyMuPDF for direct extraction and page inspection. Review AGPL/commercial licensing before commercial deployment.

```powershell
uv add pymupdf
uv run python -c "import pymupdf; print(pymupdf.__version__)"
```

## API and Python concepts

`pymupdf.open(path)` opens a document; `document.page_count` counts pages; `document[0]` accesses the first page; iteration yields Page objects, not indexes. `page.get_text("text", sort=True)` extracts plain text with heuristic spatial sorting. Other modes include blocks, words and dict. Context managers close documents even on exceptions. `enumerate(document, start=1)` provides human-readable page numbers. Collect strings in a list and join once. Path objects expose `is_file`, `suffix`, `stat` and other filesystem operations.

## Complete ingestion implementation

`src/intelligent_invoice_platform/document_ingestion.py`

```python
from pathlib import Path

import pymupdf

MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024
MAX_PAGES = 50
MIN_TEXT_CHARACTERS = 20


class DocumentIngestionError(Exception):
    pass


class InvalidDocumentError(DocumentIngestionError):
    pass


class DocumentTooLargeError(DocumentIngestionError):
    pass


class DocumentReadError(DocumentIngestionError):
    pass


class InsufficientTextError(DocumentIngestionError):
    pass


def validate_pdf_file(file_path: Path) -> None:
    if not file_path.is_file():
        raise InvalidDocumentError("Path does not point to an existing file")
    if file_path.suffix.lower() != ".pdf":
        raise InvalidDocumentError("Only PDF files are supported")
    if file_path.stat().st_size > MAX_FILE_SIZE_BYTES:
        raise DocumentTooLargeError(
            f"File exceeds the {MAX_FILE_SIZE_BYTES} byte limit"
        )


def validate_pdf_document(document: pymupdf.Document) -> None:
    if not document.is_pdf:
        raise InvalidDocumentError("Document is not a valid PDF")
    if document.needs_pass:
        raise InvalidDocumentError("Password-protected PDFs are not supported")
    if document.page_count == 0:
        raise InvalidDocumentError("PDF contains no pages")
    if document.page_count > MAX_PAGES:
        raise DocumentTooLargeError(
            f"PDF contains {document.page_count} pages. "
            f"Maximum allowed: {MAX_PAGES}"
        )


def validate_page_text(text: str, page_number: int) -> None:
    character_count = len(text.strip())
    if character_count < MIN_TEXT_CHARACTERS:
        raise InsufficientTextError(
            f"Page {page_number} contains insufficient text "
            f"({character_count} characters). "
            "OCR or further document processing may be required."
        )


def extract_pdf_text(file_path: Path) -> str:
    """Extract validated PDF text while preserving page boundaries."""
    pages: list[str] = []
    try:
        validate_pdf_file(file_path)
        with pymupdf.open(file_path) as document:
            validate_pdf_document(document)
            for page_number, page in enumerate(document, start=1):
                text = page.get_text("text", sort=True)
                validate_page_text(text, page_number)
                pages.append(f"--- Page {page_number} ---\n{text}")
    except (pymupdf.FileDataError, OSError) as exc:
        raise DocumentReadError("Unable to read or process PDF document") from exc
    return "\n\n".join(pages)
```

## Design decisions and pitfalls

- Fail fast: check path, extension and size before opening. Extension alone is not proof of format. The parser can reject malformed data before document-level checks.
- 10 MiB, 50 pages and 20 stripped characters per page are provisional limits, not standards. Exactly the maximum is accepted. Size/page limits do not bound decompressed memory or runtime.
- `needs_pass` detects password-required documents, not every possible encryption configuration.
- Insufficient text is a heuristic, not scan detection. Blank pages may be rejected; faulty OCR or mixed text/image pages may pass. Do not silently drop pages.
- Preserve German characters, monetary separators and source wording. Normalization belongs to invoice extraction, not ingestion.
- Do not compare Path to the Boolean returned by `is_file()`. Use `if not file_path.is_file()`.
- Lowercase suffix once; comparing it to uppercase `.PDF` is impossible.
- Iterate inside the context manager; after closure Page objects are unusable. `document[page]` is wrong when page is already a Page object.
- `print` is not a return value. A reusable function returns the text; the experiment prints it.
- Separate filesystem, document and page validation. Opening twice is unnecessary and creates a validation/use gap. A filesystem race still exists between path checks and opening.
- Exception chaining preserves original cause. EmptyFileError is a FileDataError subclass. Generic RuntimeError and Exception are intentionally not caught; additional specific failures may need translation after testing. Permission errors may be reported differently by filesystem APIs.

## Exception hierarchy

```mermaid
flowchart TD
 A[DocumentIngestionError] --> B[InvalidDocumentError]
 A --> C[DocumentTooLargeError]
 A --> D[DocumentReadError]
 A --> E[InsufficientTextError]
```

## Synthetic fixture generator

`experiments/create_test_invoice.py`

```python
from pathlib import Path
import pymupdf
from experiments.prompt_experiment import INVOICE_TEXT


def main() -> None:
    output_path = Path("tests/fixtures/invoices/TC-001.pdf")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((50, 50), INVOICE_TEXT.strip(), fontsize=11)
        document.save(output_path)
    print(f"PDF created: {output_path}")


if __name__ == "__main__":
    main()
```

Run `uv run python -m experiments.create_test_invoice`. The simple fixture is not a representative complex invoice layout. See file 03 for results and pending tests.
