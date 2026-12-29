import asyncio
import os
from collections import deque
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic
from typing import IO

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from intelligent_invoice_platform import document_ingestion as ingestion
from intelligent_invoice_platform.gateway.exceptions import (
    ModelNotFoundError,
    ProviderConnectionError,
    ProviderError,
    ProviderQuotaError,
    ProviderTimeoutError,
)
from intelligent_invoice_platform.gateway.providers.ollama_provider import (
    OllamaProvider,
)
from intelligent_invoice_platform.gateway.resilience import (
    ResilientLLMGateway,
    RetryConfig,
)
from intelligent_invoice_platform.gateway.service import LLMGateway
from intelligent_invoice_platform.invoice_service import process_invoice
from intelligent_invoice_platform.processing_schemas import InvoiceProcessingResult

HOSTED = os.getenv("INVOICE_PROVIDER", "ollama")
if HOSTED not in {"ollama", "groq"}:
    raise ValueError("Unsupported invoice provider")
ENABLED = (
    os.getenv("LIVE_UPLOADS", "0" if HOSTED == "groq" or os.getenv("RENDER") else "1")
    == "1"
)


def build_gateway() -> tuple[ResilientLLMGateway, str]:
    if ENABLED and HOSTED == "groq":
        if not os.getenv("GROQ_API_KEY"):
            raise RuntimeError("Missing server-side Groq credentials")
        os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
        import litellm

        from intelligent_invoice_platform.gateway.providers.litellm_provider import (
            LiteLLMProvider,
        )

        litellm.turn_off_message_logging = True
        model = "groq/openai/gpt-oss-20b"
        if not litellm.supports_response_schema(model=model):
            raise RuntimeError("Installed adapter cannot enforce the configured schema")
        primary = LLMGateway(LiteLLMProvider())
        return ResilientLLMGateway(primary, RetryConfig(max_attempts=1)), model
    local = LLMGateway(OllamaProvider())
    fallback = os.getenv("OLLAMA_FALLBACK_MODEL") or None
    config = RetryConfig(
        max_attempts=2, attempt_timeout_seconds=80, overall_timeout_seconds=165
    )
    return ResilientLLMGateway(
        local, config, local if fallback else None, fallback
    ), os.getenv("OLLAMA_MODEL", "qwen2.5:3b")


class UploadGuard:
    """Single-process limits applied before multipart parsing."""

    def __init__(self, app: ASGIApp):
        self.app = app
        self.active = 0
        self.recent: deque[float] = deque()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "POST":
            await self.app(scope, receive, send)
            return

        async def reject(status: int, detail: str) -> None:
            await JSONResponse({"detail": detail}, status)(scope, receive, send)

        if not ENABLED:
            return await reject(403, "Live uploads disabled")
        headers = dict(scope["headers"])
        if b"origin" in headers and headers[b"origin"].decode("latin1") not in origins:
            return await reject(403, "Origin not permitted")
        length = headers.get(b"content-length", b"")
        if not length.isdigit() or len(length) > 12 or b"transfer-encoding" in headers:
            return await reject(411, "Content length required")
        if int(length) > ingestion.MAX_FILE_SIZE_BYTES + 65536:
            return await reject(413, "Request too large")
        now = monotonic()
        while self.recent and self.recent[0] <= now - 60:
            self.recent.popleft()
        if self.active >= 2 or len(self.recent) >= 10:
            return await reject(429, "Busy. Try again later")
        self.recent.append(now)
        self.active += 1
        try:
            async with asyncio.timeout(180):
                await self.app(scope, receive, send)
        except TimeoutError:
            await reject(504, "Processing deadline exceeded")
        finally:
            self.active -= 1


app = FastAPI(title="Invoice processing")
gateway, MODEL = build_gateway()
app.add_middleware(UploadGuard)
origins = [
    v.strip()
    for v in os.getenv(
        "FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if v.strip() and v.strip() != "*"
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)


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
    except ProviderQuotaError as exc:
        raise HTTPException(429, "Provider quota reached") from exc
    except (ProviderError, ValidationError) as exc:
        raise HTTPException(502, "Invoice extraction failed") from exc
    except Exception as exc:
        raise HTTPException(500, "Internal processing error") from exc
