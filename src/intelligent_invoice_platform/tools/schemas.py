from pydantic import BaseModel, ConfigDict, Field


class LookupSupplierArguments(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    supplier_name: str = Field(
        min_length=1,
        pattern=r"\S",
        description="The name of the supplier",
    )


class CheckDuplicateInvoiceArguments(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    supplier_id: str = Field(
        min_length=1,
        pattern=r"\S",
        description="Unique identifier of the supplier",
    )
    invoice_number: str = Field(
        min_length=1,
        pattern=r"\S",
        description="Unique invoice number assigned by the supplier",
    )


class LookupPurchaseOrderArguments(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
    )

    purchase_order_number: str = Field(
        min_length=1,
        pattern=r"\S",
        description="The purchase order number",
    )
