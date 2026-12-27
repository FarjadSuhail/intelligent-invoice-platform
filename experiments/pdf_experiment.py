from pathlib import Path

from intelligent_invoice_platform.document_ingestion import (
    extract_pdf_text,
)


def main() -> None:
    file_path = Path("tests/fixtures/invoices/TC-001.pdf")

    source = extract_pdf_text(file_path)

    print(source)


if __name__ == "__main__":
    main()