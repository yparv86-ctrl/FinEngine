"""Resolve an explicitly selected Indian listing to its market-data identifier."""

import re

from .guards import ValuationError

_SUFFIX = {"NSE": ".NS", "BSE": ".BO"}


def indian_provider_symbol(symbol: str, exchange: str) -> str:
    """Accept NSE symbols or six-digit BSE codes, optionally already suffixed."""
    exchange = exchange.strip().upper()
    if exchange not in _SUFFIX:
        raise ValuationError("Select NSE or BSE.")
    suffix = _SUFFIX[exchange]
    base = symbol.strip().upper().removesuffix(suffix)
    pattern = r"[0-9]{6}" if exchange == "BSE" else r"[A-Z0-9][A-Z0-9&-]{0,19}"
    if not re.fullmatch(pattern, base):
        raise ValuationError(f"Invalid {exchange} listing identifier.")
    return base + suffix
