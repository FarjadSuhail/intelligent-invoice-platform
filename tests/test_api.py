import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from intelligent_invoice_platform import api
from intelligent_invoice_platform.gateway.exceptions import ProviderConnectionError
from intelligent_invoice_platform.gateway.schemas import LLMResponse

PDF = (Path(__file__).parent / "fixtures/invoices/TC-001.pdf").read_bytes()
client = TestClient(api.app)


def upload(data: bytes, name: str = "sample.pdf"):
    return client.post(
        "/invoices/process", files={"file": (name, data, "application/pdf")}
    )


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize("gross,review", [("119.00", False), ("120.00", True)])
def test_process(gross, review):
    invoice = {
        "invoice_number": "TEST-1",
        "supplier_name": "Muster GmbH",
        "invoice_date": "2026-03-15",
        "due_date": "2026-04-14",
        "currency": "EUR",
        "net_amount": "100.00",
        "tax_amount": "19.00",
        "gross_amount": gross,
    }
    result = LLMResponse(
        content=json.dumps(invoice), model="test", provider="mock", latency_ms=1
    )
    with (
        patch.object(api.gateway, "generate", return_value=result),
        patch.object(api, "process_invoice", wraps=api.process_invoice) as service,
    ):
        response = upload(PDF, "../../client.pdf")
    path = service.call_args.args[0]
    assert path.name != "client.pdf" and not path.exists()
    assert response.status_code == 200
    body = response.json()
    assert body["invoice"] == invoice
    assert body["validation"]["requires_review"] is review
    if review:
        assert body["validation"]["issues"][0]["code"] == "GROSS_MISMATCH"


@pytest.mark.parametrize(
    "name,data,status",
    [
        ("text.txt", b"text", 415),
        ("empty.pdf", b"", 400),
        ("fake.pdf", b"not a PDF", 400),
        ("large.pdf", b"x" * (64 * 1024 + 1), 413),
    ],
)
def test_rejected_upload(name, data, status, monkeypatch):
    monkeypatch.setattr(api.ingestion, "MAX_FILE_SIZE_BYTES", 64 * 1024)
    with patch.object(api.gateway, "generate") as generate:
        assert upload(data, name).status_code == status
        generate.assert_not_called()


def test_provider_failure():
    service = AsyncMock(side_effect=ProviderConnectionError("private details"))
    with patch.object(api, "process_invoice", service):
        response = upload(PDF)
    assert response.status_code == 503
    assert "private details" not in response.text
    assert not service.call_args.args[0].exists()
