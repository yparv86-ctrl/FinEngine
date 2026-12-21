"""Audited consolidated revenue from operations, INR crore, March year ends."""
from math import isfinite

import pandas as pd

from .guards import ValuationError

FILING = "https://www.ril.com/sites/default/files/2025-08/RIL-Integrated-Annual-Report-2024-25.pdf#page=100"
REVENUE = {"2024-03-31": 914472, "2025-03-31": 980136}


def reconcile_revenue(symbol, income):
    if symbol not in ("RELIANCE.NS", "500325.BO"):
        raise ValuationError("No audited filing reference is configured for this issuer.")
    if "Total Revenue" not in income.index:
        raise ValuationError("Provider annual revenue is unavailable.")
    annual = income.loc["Total Revenue"].copy()
    annual.index = pd.to_datetime(annual.index).strftime("%Y-%m-%d")
    if annual.index.has_duplicates:
        raise ValuationError("Duplicate fiscal periods in provider history.")
    for period, crore in REVENUE.items():
        observed = float(annual.get(period, float("nan"))) / 1e7
        if not isfinite(observed) or abs(observed - crore) > 0.5:
            raise ValuationError(f"Revenue for {period} does not reconcile to the audited consolidated filing.")
