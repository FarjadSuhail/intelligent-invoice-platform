from pydantic import BaseModel, ConfigDict

from intelligent_invoice_platform.invoice_schemas import (
    InvoiceExtraction,
)
from intelligent_invoice_platform.validation_schemas import (
    InvoiceValidationResult,
)


class InvoiceProcessingResult(BaseModel):
    """Represent the complete invoice processing outcome."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    invoice: InvoiceExtraction
    validation: InvoiceValidationResult