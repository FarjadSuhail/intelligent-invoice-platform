from intelligent_invoice_platform.tools.schemas import (
    CheckDuplicateInvoiceArguments,
    LookupPurchaseOrderArguments,
    LookupSupplierArguments,
)

LOOKUP_SUPPLIER_TOOL = {
    "type": "function",
    "function": {
        "name": "lookup_supplier",
        "description": (
            "Look up supplier registration information using the supplier's name."
        ),
        "parameters": LookupSupplierArguments.model_json_schema(),
    },
}

CHECK_DUPLICATE_INVOICE_TOOL = {
    "type": "function",
    "function": {
        "name": "check_duplicate_invoice",
        "description": (
            "Check whether an invoice with the specified invoice "
            "number has already been registered for the given supplier."
        ),
        "parameters": CheckDuplicateInvoiceArguments.model_json_schema(),
    },
}

LOOKUP_PURCHASE_ORDER_TOOL = {
    "type": "function",
    "function": {
        "name": "lookup_purchase_order",
        "description": (
            "Retrieve purchase order details using the specified purchase order number."
        ),
        "parameters": LookupPurchaseOrderArguments.model_json_schema(),
    },
}

INVOICE_TOOLS = [
    LOOKUP_SUPPLIER_TOOL,
    CHECK_DUPLICATE_INVOICE_TOOL,
    LOOKUP_PURCHASE_ORDER_TOOL,
]
