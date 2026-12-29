import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import IO

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import ValidationError

from intelligent_invoice_platform import document_ingestion as ingestion
from intelligent_invoice_platform.gateway.exceptions import (
    ModelNotFoundError,
    ProviderConnectionError,
    ProviderError,
    ProviderTimeoutError,
)
from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_service import process_invoice
from intelligent_invoice_platform.processing_schemas import InvoiceProcessingResult

app = FastAPI(title="Invoice processing")
gateway = LLMGateway(OllamaProvider())
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def _save_pdf(upload: UploadFile, output: IO[bytes]) -> None:
    if not (upload.filename or "").lower().endswith(".pdf"):
        raise HTTPException(415, "Only PDF uploads are supported")

    size = 0
    while chunk := upload.file.read(64 * 1024):
        size += len(chunk)
        if size > ingestion.MAX_FILE_SIZE_BYTES:
            raise ingestion.DocumentTooLargeError
        output.write(chunk)
    if not size:
        raise HTTPException(400, "Empty PDF upload")
    output.close()


@app.post("/invoices/process")
async def process_upload(file: UploadFile) -> InvoiceProcessingResult:
    try:
        # Close before PyMuPDF reopens the file on Windows. Context exit unlinks it.
        with NamedTemporaryFile(suffix=".pdf", delete_on_close=False) as temp:
            await run_in_threadpool(_save_pdf, file, temp.file)
            return await process_invoice(Path(temp.name), gateway, MODEL)
    except HTTPException:
        raise
    except ingestion.DocumentTooLargeError as exc:
        raise HTTPException(413, "PDF exceeds size or page limit") from exc
    except ingestion.InsufficientTextError as exc:
        raise HTTPException(422, "Insufficient extractable text") from exc
    except ingestion.DocumentIngestionError as exc:
        raise HTTPException(400, "Invalid or unreadable PDF") from exc
    except (ProviderConnectionError, ModelNotFoundError) as exc:
        raise HTTPException(503, "Invoice model unavailable") from exc
    except ProviderTimeoutError as exc:
        raise HTTPException(504, "Invoice processing timed out") from exc
    except (ProviderError, ValidationError) as exc:
        raise HTTPException(502, "Invoice extraction failed") from exc
    except Exception as exc:
        raise HTTPException(500, "Internal processing error") from exc
