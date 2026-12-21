"""Per-share scenarios with all inputs expressed in one nominal currency."""
from math import isfinite

from .guards import ValuationError


def residual_income(book, roe, payout, cost, years):
    """Clean surplus, constant ROE and payout, zero residual income after year N."""
    if not all(map(isfinite, (book, roe, payout, cost))) or book <= 0 or cost <= 0:
        raise ValuationError("Enter positive opening book value and cost of equity.")
    if not 0 <= payout <= 1 or not 1 <= years <= 30 or not isinstance(years, int) or roe < 0:
        raise ValuationError("Use nonnegative ROE, a payout of 0–100%, and 1–30 whole years.")
    value = book
    schedule = []
    for year in range(1, years + 1):
        earnings = book * roe
        residual = earnings - cost * book
        pv = residual / (1 + cost) ** year
        value += pv
        closing = book + earnings * (1 - payout)
        schedule.append((year, book, earnings, residual, pv, closing))
        book = closing
    return value, schedule


def implied_fcff_growth(price, fcff, debt, cash, shares, wacc, terminal, years):
    """Solve constant explicit FCFF growth followed by Gordon terminal growth."""
    if not all(map(isfinite, (price, fcff, debt, cash, shares, wacc, terminal))):
        raise ValuationError("All inputs must be finite.")
    if min(price, fcff, shares, wacc) <= 0 or min(debt, cash) < 0 or not -1 < terminal < wacc:
        raise ValuationError("Check positive FCFF, shares, price and WACC. Terminal growth must be below WACC.")
    if not isinstance(years, int) or not 1 <= years <= 30:
        raise ValuationError("Use 1–30 whole forecast years.")
    target = price * shares + debt - cash
    if target <= 0:
        raise ValuationError("Implied enterprise value must be positive.")

    def enterprise(growth):
        ratio = (1 + growth) / (1 + wacc)
        return fcff * (sum(ratio ** t for t in range(1, years + 1))
                       + ratio ** years * (1 + terminal) / (wacc - terminal))

    low, high = -0.99, 1.0
    if not enterprise(low) <= target <= enterprise(high):
        raise ValuationError("No solution within the supported annual growth range (−99% to 100%).")
    for _ in range(64):
        mid = (low + high) / 2
        if enterprise(mid) < target:
            low = mid
        else:
            high = mid
    return (low + high) / 2
