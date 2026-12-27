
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

                pages.append(
                    f"--- Page {page_number} ---\n{text}"
                )

    except (pymupdf.FileDataError, OSError) as exc:
        raise DocumentReadError(
            "Unable to read or process PDF document"
        ) from exc

    return "\n\n".join(pages)


def validate_pdf_file(file_path: Path) -> None:
    """Validate filesystem properties before opening a PDF."""

    if not file_path.is_file():
        raise InvalidDocumentError(
            "Path does not point to an existing file"
        )

    if file_path.suffix.lower() != ".pdf":
        raise InvalidDocumentError(
            "Only PDF files are supported"
        )

    if file_path.stat().st_size > MAX_FILE_SIZE_BYTES:
        raise DocumentTooLargeError(
            f"File exceeds the {MAX_FILE_SIZE_BYTES} byte limit"
        )
        
def validate_pdf_document(
    document: pymupdf.Document,
) -> None:
    """Validate the properties of an opened PDF document."""

    if not document.is_pdf:
        raise InvalidDocumentError(
            "Document is not a valid PDF"
        )

    if document.needs_pass:
        raise InvalidDocumentError(
            "Password-protected PDFs are not supported"
        )

    if document.page_count == 0:
        raise InvalidDocumentError(
            "PDF contains no pages"
        )

    if document.page_count > MAX_PAGES:
        raise DocumentTooLargeError(
            f"PDF contains {document.page_count} pages. "
            f"Maximum allowed: {MAX_PAGES}"
        )

def validate_page_text(
    text: str,
    page_number: int,
) -> None:
    """Check whether a page contains sufficient extractable text."""

    character_count = len(text.strip())

    if character_count < MIN_TEXT_CHARACTERS:
        raise InsufficientTextError(
            f"Page {page_number} contains insufficient text "
            f"({character_count} characters). "
            "OCR or further document processing may be required."
        )