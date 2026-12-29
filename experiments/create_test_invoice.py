from pathlib import Path

import pymupdf

from experiments.prompt_experiment import INVOICE_TEXT


def main() -> None:
    output_path = Path(
        "tests/fixtures/invoices/TC-001.pdf"
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with pymupdf.open() as document:
        page = document.new_page()

        page.insert_text(
            (50, 50),
            INVOICE_TEXT.strip(),
            fontsize=11,
        )

        document.save(output_path)

    print(f"PDF created: {output_path}")


if __name__ == "__main__":
    main()