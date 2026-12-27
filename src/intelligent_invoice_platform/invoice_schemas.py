from datetime import date

from pydantic import BaseModel, ConfigDict, field_validator, Field
import re

from typing import Annotated

CurrencyCode = Annotated[
    str,
    Field(pattern=r"^[A-Z]{3}$")
]

MonetaryAmount = Annotated[
    str,
    Field(pattern=r"^-?[0-9]+\.[0-9]{2}$")
]

ISODateString = Annotated[
    str,
    Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
]
class InvoiceExtraction(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    invoice_number: str | None
    supplier_name: str | None
    invoice_date: ISODateString | None
    due_date: ISODateString | None
    currency: CurrencyCode | None
    net_amount: MonetaryAmount | None
    tax_amount: MonetaryAmount | None
    gross_amount: MonetaryAmount | None

    @field_validator("invoice_number", "supplier_name")
    @classmethod
    def validate_nonblank(cls, value: str | None) -> str | None:
        if value is None:
            return None

        if not value.strip():
            raise ValueError("Value must not be blank")

        return value

    @field_validator("invoice_date", "due_date")
    @classmethod
    def validate_date(cls, value: str | None) -> str | None:
        if value is None:
            return None

        try:
            parsed_date = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(
                "Date must be a valid YYYY-MM-DD date"
            ) from exc

        if parsed_date.isoformat() != value:
            raise ValueError("Date must use YYYY-MM-DD format")

        return value
    
    @field_validator("net_amount", "tax_amount", "gross_amount")
    @classmethod
    def validate_amount(cls, value: str | None) -> str | None:
        if value is None:
            return None

        if not re.fullmatch(r"-?[0-9]+\.[0-9]{2}", value):
            raise ValueError(
                "Amount must be a decimal string with two fractional digits"
            )
        return value
    
    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        
        if not re.fullmatch(r"[A-Z]{3}", value):
            raise ValueError(
                "Currency must contain exactly three uppercase ASCII letters"
            )
        
        return value