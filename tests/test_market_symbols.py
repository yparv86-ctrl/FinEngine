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


def test_live_metadata_required_before_labeling_values():
    from finenginepy.market_symbols import verified_indian_listing
    metadata = dict(symbol="RELIANCE.NS", exchange="NSI", currency="INR", financialCurrency="INR")
    assert verified_indian_listing("RELIANCE", "NSE", metadata) == "RELIANCE.NS"
    for key in metadata:
        with pytest.raises(ValuationError):
            verified_indian_listing("RELIANCE", "NSE", {**metadata, key: None})


def test_us_paths_do_not_apply_dollar_assumptions_to_indian_listings():
    from finenginepy.data_fetcher import fetch_raw_data
    from finenginepy.guards import sanitize_peer_list, sanitize_ticker
    for operation in (fetch_raw_data, sanitize_peer_list, sanitize_ticker):
        with pytest.raises(ValuationError, match="Research Scenarios"):
            operation("INFY.NS")
