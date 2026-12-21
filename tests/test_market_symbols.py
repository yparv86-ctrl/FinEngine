import pytest

from finenginepy.guards import ValuationError
from finenginepy.market_symbols import indian_provider_symbol


@pytest.mark.parametrize("symbol, exchange, expected", [
    (" reliance ", "nse", "RELIANCE.NS"),
    ("M&M.NS", "NSE", "M&M.NS"),
    ("500325", "BSE", "500325.BO"),
    ("500325.bo", "BSE", "500325.BO"),
])
def test_resolves_selected_listing(symbol, exchange, expected):
    assert indian_provider_symbol(symbol, exchange) == expected


@pytest.mark.parametrize("symbol, exchange", [
    ("500325.BO", "NSE"), ("RELIANCE", "BSE"), ("=ABC", "NSE"),
    ("12345", "BSE"), ("", "NSE"), ("AAPL", "OTHER"),
])
def test_rejects_invalid_or_conflicting_listing(symbol, exchange):
    with pytest.raises(ValuationError):
        indian_provider_symbol(symbol, exchange)
