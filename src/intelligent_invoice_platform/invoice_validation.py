
# from datetime import date
# from decimal import Decimal

# from intelligent_invoice_platform.invoice_schemas import (
#     InvoiceExtraction,
# )
# from intelligent_invoice_platform.validation_schemas import (
#     InvoiceValidationResult,
#     ValidationIssue,
#     ValidationSeverity,
# )


# MONETARY_TOLERANCE = Decimal("0.01")

# REQUIRED_FIELDS = (
#     "invoice_number",
#     "supplier_name",
#     "invoice_date",
#     "currency",
# )


# def calculate_gross_discrepancy(
#     net_amount: Decimal,
#     tax_amount: Decimal,
#     gross_amount: Decimal,
# ) -> Decimal:
#     """Calculate the absolute difference from the expected gross."""

#     expected_gross = net_amount + tax_amount

#     return abs(expected_gross - gross_amount)


# def validate_required_fields(
#     invoice: InvoiceExtraction,
# ) -> list[ValidationIssue]:
#     """Check whether business-critical invoice fields are present."""

#     issues: list[ValidationIssue] = []

#     for field in REQUIRED_FIELDS:
#         if getattr(invoice, field) is None:
#             issues.append(
#                 ValidationIssue(
#                     code="MISSING_FIELD",
#                     severity=ValidationSeverity.ERROR,
#                     message=f"Required field '{field}' is missing.",
#                     fields=[field],
#                 )
#             )

#     if invoice.due_date is None:
#         issues.append(
#             ValidationIssue(
#                 code="MISSING_FIELD",
#                 severity=ValidationSeverity.WARNING,
#                 message="Payment deadline is missing.",
#                 fields=["due_date"],
#             )
#         )

#     return issues


# def validate_financial_totals(
#     invoice: InvoiceExtraction,
# ) -> list[ValidationIssue]:
#     """Check whether the invoice totals are financially consistent."""

#     if (
#         invoice.net_amount is None
#         or invoice.tax_amount is None
#         or invoice.gross_amount is None
#     ):
#         return [
#             ValidationIssue(
#                 code="INCOMPLETE_TOTALS",
#                 severity=ValidationSeverity.WARNING,
#                 message=(
#                     "Financial consistency cannot be verified "
#                     "because one or more monetary amounts are missing."
#                 ),
#                 fields=[
#                     "net_amount",
#                     "tax_amount",
#                     "gross_amount",
#                 ],
#             )
#         ]

#     net = Decimal(invoice.net_amount)
#     tax = Decimal(invoice.tax_amount)
#     gross = Decimal(invoice.gross_amount)

#     discrepancy = calculate_gross_discrepancy(
#         net, tax, gross
#     )

#     if discrepancy > MONETARY_TOLERANCE:
#         return [
#             ValidationIssue(
#                 code="GROSS_MISMATCH",
#                 severity=ValidationSeverity.ERROR,
#                 message=(
#                     f"Expected gross amount: {net + tax}. "
#                     f"Extracted gross amount: {gross}. "
#                     f"Discrepancy: {discrepancy}. "
#                     f"Allowed tolerance: {MONETARY_TOLERANCE}."
#                 ),
#                 fields=[
#                     "net_amount",
#                     "tax_amount",
#                     "gross_amount",
#                 ],
#             )
#         ]

#     return []


# def validate_date_order(
#     invoice: InvoiceExtraction,
# ) -> list[ValidationIssue]:
#     """Check whether the payment deadline precedes the invoice date."""

#     if invoice.invoice_date is None or invoice.due_date is None:
#         return []

#     invoice_date = date.fromisoformat(invoice.invoice_date)
#     due_date = date.fromisoformat(invoice.due_date)

#     if due_date < invoice_date:
#         return [
#             ValidationIssue(
#                 code="INVALID_DATE_ORDER",
#                 severity=ValidationSeverity.ERROR,
#                 message=(
#                     f"Due date {due_date} precedes "
#                     f"invoice date {invoice_date}."
#                 ),
#                 fields=[
#                     "invoice_date",
#                     "due_date",
#                 ],
#             )
#         ]

#     return []


# def validate_invoice(
#     invoice: InvoiceExtraction,
# ) -> InvoiceValidationResult:
#     """Execute all business rules and aggregate their findings."""

#     issues: list[ValidationIssue] = []

#     issues.extend(validate_required_fields(invoice))
#     issues.extend(validate_financial_totals(invoice))
#     issues.extend(validate_date_order(invoice))

#     return InvoiceValidationResult(
#         issues=issues,
#         requires_review=bool(issues),
#     )




from datetime import date
from decimal import Decimal

from intelligent_invoice_platform.invoice_schemas import (
    InvoiceExtraction,
)
from intelligent_invoice_platform.validation_schemas import (
    InvoiceValidationResult,
    ValidationIssue,
    ValidationSeverity,
)


MONETARY_TOLERANCE = Decimal("0.01")

REQUIRED_FIELDS = (
    "invoice_number",
    "supplier_name",
    "invoice_date",
    "currency",
)


def calculate_gross_discrepancy(
    net_amount: Decimal,
    tax_amount: Decimal,
    gross_amount: Decimal,
) -> Decimal:
    """Calculate the absolute difference from the expected gross."""

    expected_gross = net_amount + tax_amount

    return abs(expected_gross - gross_amount)


def validate_required_fields(
    invoice: InvoiceExtraction,
) -> list[ValidationIssue]:
    """Check whether business-critical invoice fields are present."""

    issues: list[ValidationIssue] = []

    for field in REQUIRED_FIELDS:
        if getattr(invoice, field) is None:
            issues.append(
                ValidationIssue(
                    code="MISSING_FIELD",
                    severity=ValidationSeverity.ERROR,
                    message=f"Required field '{field}' is missing.",
                    fields=[field],
                )
            )

    if invoice.due_date is None:
        issues.append(
            ValidationIssue(
                code="MISSING_FIELD",
                severity=ValidationSeverity.WARNING,
                message="Payment deadline is missing.",
                fields=["due_date"],
            )
        )

    return issues


def validate_financial_totals(
    invoice: InvoiceExtraction,
) -> list[ValidationIssue]:
    """Check whether the invoice totals are financially consistent."""

    if (
        invoice.net_amount is None
        or invoice.tax_amount is None
        or invoice.gross_amount is None
    ):
        return [
            ValidationIssue(
                code="INCOMPLETE_TOTALS",
                severity=ValidationSeverity.WARNING,
                message=(
                    "Financial consistency cannot be verified "
                    "because one or more monetary amounts are missing."
                ),
                fields=[
                    "net_amount",
                    "tax_amount",
                    "gross_amount",
                ],
            )
        ]

    net = Decimal(invoice.net_amount)
    tax = Decimal(invoice.tax_amount)
    gross = Decimal(invoice.gross_amount)

    discrepancy = calculate_gross_discrepancy(
        net, tax, gross
    )

    if discrepancy > MONETARY_TOLERANCE:
        return [
            ValidationIssue(
                code="GROSS_MISMATCH",
                severity=ValidationSeverity.ERROR,
                message=(
                    f"Expected gross amount: {net + tax}. "
                    f"Extracted gross amount: {gross}. "
                    f"Discrepancy: {discrepancy}. "
                    f"Allowed tolerance: {MONETARY_TOLERANCE}."
                ),
                fields=[
                    "net_amount",
                    "tax_amount",
                    "gross_amount",
                ],
            )
        ]

    return []


def validate_date_order(
    invoice: InvoiceExtraction,
) -> list[ValidationIssue]:
    """Check whether the payment deadline precedes the invoice date."""

    if invoice.invoice_date is None or invoice.due_date is None:
        return []

    invoice_date = date.fromisoformat(invoice.invoice_date)
    due_date = date.fromisoformat(invoice.due_date)

    if due_date < invoice_date:
        return [
            ValidationIssue(
                code="INVALID_DATE_ORDER",
                severity=ValidationSeverity.ERROR,
                message=(
                    f"Due date {due_date} precedes "
                    f"invoice date {invoice_date}."
                ),
                fields=[
                    "invoice_date",
                    "due_date",
                ],
            )
        ]

    return []


def validate_invoice(
    invoice: InvoiceExtraction,
) -> InvoiceValidationResult:
    """Execute all business rules and aggregate their findings."""

    issues: list[ValidationIssue] = []

    issues.extend(validate_required_fields(invoice))
    issues.extend(validate_financial_totals(invoice))
    issues.extend(validate_date_order(invoice))

    return InvoiceValidationResult(issues=issues)
