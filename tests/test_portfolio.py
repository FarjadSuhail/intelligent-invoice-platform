import asyncio
import hashlib
import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from intelligent_invoice_platform import api
from intelligent_invoice_platform.gateway.exceptions import (
    ModelNotFoundError,
    ProviderConnectionError,
    ProviderQuotaError,
)
from intelligent_invoice_platform.gateway.resilience import (
    ResilientLLMGateway,
    RetryConfig,
)
from intelligent_invoice_platform.gateway.schemas import LLMRequest, Message
from intelligent_invoice_platform.invoice_schemas import InvoiceExtraction
from intelligent_invoice_platform.invoice_validation import validate_invoice


def test_guard(monkeypatch):
    client = TestClient(api.app)
    monkeypatch.setattr(api, "ENABLED", False)
    path = "/invoices/process"
    assert client.post(path).status_code == 403
    monkeypatch.setattr(api, "ENABLED", True)
    assert (
        client.post(path, headers={"transfer-encoding": "chunked"}).status_code == 411
    )
    assert (
        client.post(path, headers={"origin": "https://unknown.example"}).status_code
        == 403
    )
    assert client.post(path, headers={"content-length": "11000000"}).status_code == 413
    # Isolate the admission counter from the API tests' shared app.
    guard = api.UploadGuard(api.FastAPI())
    guard.active = 2
    assert TestClient(guard).post(path).status_code == 429
    guard.active = 0
    limited = TestClient(guard)
    for _ in range(10):
        assert limited.post(path).status_code == 404
    assert limited.post(path).status_code == 429
    for origin, allowed in [
        ("http://localhost:5173", True),
        ("https://unknown.example", False),
    ]:
        r = client.options(
            path, headers={"origin": origin, "access-control-request-method": "POST"}
        )
        assert ("access-control-allow-origin" in r.headers) == allowed


def test_hosted_requires_credentials(monkeypatch):
    monkeypatch.setattr(api, "HOSTED", "groq")
    monkeypatch.setattr(api, "ENABLED", True)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="credentials"):
        api.build_gateway()


@pytest.mark.parametrize(
    "error,count",
    [(ModelNotFoundError, 1), (ProviderConnectionError, 2), (ProviderQuotaError, 1)],
)
def test_resilience(error, count):
    primary = AsyncMock()
    primary.generate.side_effect = error()
    backup = AsyncMock()
    gateway = ResilientLLMGateway(
        primary, RetryConfig(max_attempts=2, base_delay_seconds=0), backup, "backup"
    )
    req = LLMRequest(model="primary", messages=[Message(role="user", content="hello")])
    if error == ProviderQuotaError:
        with pytest.raises(error):
            asyncio.run(gateway.generate(req))
        backup.generate.assert_not_called()
    else:
        asyncio.run(gateway.generate(req))
        assert backup.generate.await_args.args[0].model == "backup"
    assert primary.generate.await_count == count


@pytest.mark.parametrize("key", "abc")
def test_recording(key):
    path = Path("frontend/public/samples") / f"{key}.pdf"
    record = json.loads(path.with_suffix(".json").read_text())
    assert record["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    result = record["result"]
    invoice = InvoiceExtraction.model_validate(result["invoice"])
    assert validate_invoice(invoice).model_dump(mode="json") == result["validation"]
