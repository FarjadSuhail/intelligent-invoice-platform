from decimal import Decimal

MONETARY_TOLERANCE = Decimal("0.01")


def calculate_gross_discrepancy(
    net_amount: Decimal,
    tax_amount: Decimal,
    gross_amount: Decimal,
) -> Decimal:
    """Calculate the absolute difference from the expected gross."""
    expected_gross = net_amount + tax_amount

    abs_diff = abs(expected_gross - gross_amount)

    return abs_diff