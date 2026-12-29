"""Generate the three public synthetic PDFs and record local inference, without corrections."""

import asyncio
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import pymupdf

from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_service import process_invoice

ROOT = Path(__file__).resolve().parents[1] / "frontend/public/samples"
MODEL = "qwen2.5:3b"


def create_pdf(
    path: Path, number: str, supplier: str, gross: str, german: bool, missing: bool
) -> None:
    with pymupdf.open() as doc:
        page = doc.new_page(width=595, height=842)
        ink = (0.09, 0.16, 0.29)
        blue = (0.12, 0.31, 0.83)

        def label(
            x: int, y: int, text: str, size: int = 12, bold: bool = False
        ) -> None:
            page.insert_text(
                (x, y),
                text,
                fontsize=size,
                fontname="hebo" if bold else "helv",
                color=ink,
            )

        page.draw_rect((0, 0, 595, 10), color=blue, fill=blue)
        label(50, 74, supplier, 21, True)
        label(50, 100, "Berlin, Deutschland" if german else "Bristol, United Kingdom")
        label(50, 185, "RECHNUNG" if german else "INVOICE", 32, True)
        label(50, 228, ("Rechnungsnummer: " if german else "Invoice number: ") + number)
        label(
            50,
            254,
            "Rechnungsdatum: 15.03.2026" if german else "Invoice date: 2026-03-15",
        )
        if not missing:
            label(
                50, 280, "Fällig am: 14.04.2026" if german else "Due date: 2026-04-14"
            )
        label(
            50,
            353,
            "Rechnung an: Demo Büro KG" if german else "Bill to: Example Studio Ltd",
        )
        page.draw_rect((45, 400, 550, 445), color=None, fill=(0.93, 0.95, 1))
        label(55, 428, "Leistung" if german else "Description", 12, True)
        label(410, 428, "Betrag" if german else "Amount", 12, True)
        amount = "1.000,00 EUR" if german else "EUR 1000.00"
        label(55, 480, "IT-Beratung" if german else "Software consulting")
        label(410, 480, amount)
        label(270, 553, "Nettobetrag" if german else "Net amount")
        label(410, 553, amount)
        if not missing:
            label(270, 585, "Umsatzsteuer" if german else "Tax amount")
            label(410, 585, "190,00 EUR" if german else "EUR 190.00")
        page.draw_line((265, 613), (550, 613), color=blue)
        label(270, 648, "Bruttobetrag" if german else "Gross amount", 14, True)
        label(410, 648, gross, 14, True)
        label(
            50, 790, "SYNTHETIC DEMONSTRATION DOCUMENT   /   NOT FOR PAYMENT", 10, True
        )
        doc.save(path, deflate=True)


async def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    gateway = LLMGateway(OllamaProvider())
    for key, args in {
        "a": ("RE-2026-042", "Muster GmbH", "1.190,00 EUR", True, False),
        "b": ("INV-2026-018", "North Quay Demo Ltd", "EUR 1250.00", False, False),
        "c": ("INV-2026-031", "Finch Example Ltd", "EUR 1190.00", False, True),
    }.items():
        path = ROOT / f"{key}.pdf"
        create_pdf(path, *args)
        result = await process_invoice(path, gateway, MODEL)
        record = {
            "provider": "ollama",
            "model": MODEL,
            "recordedAt": datetime.now(UTC).isoformat(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "result": result.model_dump(mode="json"),
        }
        print(key, record, flush=True)
        path.with_suffix(".json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    asyncio.run(main())
