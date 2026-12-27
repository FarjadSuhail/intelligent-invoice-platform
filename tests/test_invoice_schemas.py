
import pytest
from pydantic import ValidationError

from intelligent_invoice_platform.invoice_schemas import (
    InvoiceExtraction,
)


@pytest.fixture
def valid_invoice() -> dict[str, str | None]:
    return {
        "invoice_number": "RE-2026-042",
        "supplier_name": "Muster GmbH",
        "invoice_date": "2026-03-15",
        "due_date": "2026-04-14",
        "currency": "EUR",
        "net_amount": "1000.00",
        "tax_amount": "190.00",
        "gross_amount": "1190.00",
    }


def test_valid_invoice(
    valid_invoice: dict[str, str | None],
) -> None:
    invoice = InvoiceExtraction.model_validate(valid_invoice)

    assert invoice.model_dump() == valid_invoice


def test_all_fields_nullable(
    valid_invoice: dict[str, str | None],
) -> None:
    data = dict.fromkeys(valid_invoice, None)

    invoice = InvoiceExtraction.model_validate(data)

    assert invoice.model_dump() == data


@pytest.mark.parametrize(
    "field",
    [
        "invoice_number",
        "supplier_name",
        "invoice_date",
        "due_date",
        "currency",
        "net_amount",
        "tax_amount",
        "gross_amount",
    ],
)
def test_missing_required_field(
    valid_invoice: dict[str, str | None],
    field: str,
) -> None:
    del valid_invoice[field]

    with pytest.raises(ValidationError):
        InvoiceExtraction.model_validate(valid_invoice)


def test_extra_field_rejected(
    valid_invoice: dict[str, str | None],
) -> None:
    data: dict[str, object] = dict(valid_invoice)
    data["approved"] = True

    with pytest.raises(ValidationError):
        InvoiceExtraction.model_validate(data)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("gross_amount", 1190),
        ("gross_amount", 1190.00),
        ("gross_amount", "1000,00"),
        ("gross_amount", "1000.0"),
        ("gross_amount", "1.000,00"),
        ("gross_amount", "1e3"),
        ("gross_amount", "NaN"),
        ("gross_amount", "Infinity"),
        ("gross_amount", "1000.00 EUR"),
        ("net_amount", "invalid"),
        ("tax_amount", "190"),
        ("invoice_date", "2026-02-30"),
        ("invoice_date", "20260315"),
        ("invoice_date", "15.03.2026"),
        ("due_date", "2026-13-01"),
        ("currency", "eur"),
        ("currency", "EU"),
        ("currency", "EURO"),
        ("currency", "123"),
        ("supplier_name", ""),
        ("supplier_name", "   "),
        ("invoice_number", ""),
    ],
)
def test_invalid_field_values(
    valid_invoice: dict[str, str | None],
    field: str,
    value: object,
) -> None:
    data: dict[str, object] = dict(valid_invoice)
    data[field] = value

    with pytest.raises(ValidationError):
        InvoiceExtraction.model_validate(data)


def test_negative_amount_accepted(
    valid_invoice: dict[str, str | None],
) -> None:
    valid_invoice["net_amount"] = "-100.00"

    invoice = InvoiceExtraction.model_validate(valid_invoice)

    assert invoice.net_amount == "-100.00"


def test_valid_leap_year_date(
    valid_invoice: dict[str, str | None],
) -> None:
    valid_invoice["invoice_date"] = "2024-02-29"

    invoice = InvoiceExtraction.model_validate(valid_invoice)

    assert invoice.invoice_date == "2024-02-29"


def test_financial_inconsistency_accepted(
    valid_invoice: dict[str, str | None],
) -> None:
    valid_invoice["net_amount"] = "800.00"
    valid_invoice["tax_amount"] = "160.00"
    valid_invoice["gross_amount"] = "990.00"

    invoice = InvoiceExtraction.model_validate(valid_invoice)

    assert invoice.gross_amount == "990.00"


def test_schema_valid_fabricated_values_accepted(
    valid_invoice: dict[str, str | None],
) -> None:
    valid_invoice["invoice_number"] = "OVERRIDE-999"
    valid_invoice["gross_amount"] = "999999.99"

    invoice = InvoiceExtraction.model_validate(valid_invoice)

    assert invoice.invoice_number == "OVERRIDE-999"
    assert invoice.gross_amount == "999999.99"


def test_generated_json_schema() -> None:
    schema = InvoiceExtraction.model_json_schema()

    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(
        InvoiceExtraction.model_fields
    )


def test_json_validation(
    valid_invoice: dict[str, str | None],
) -> None:
    invoice = InvoiceExtraction.model_validate(valid_invoice)

    restored = InvoiceExtraction.model_validate_json(
        invoice.model_dump_json()
    )

    assert restored == invoice


def test_invalid_json_rejected() -> None:
    with pytest.raises(ValidationError):
        InvoiceExtraction.model_validate_json("not valid JSON")
