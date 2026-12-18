import pandas as pd
import pytest

from finenginepy.guards import (
    ValuationError, sanitize_peer_list, sanitize_ticker, validate_company,
)


def test_screener_normalizes_and_caps_unique_peers():
    assert sanitize_ticker(" brk-b ") == "BRK-B"
    peers = [f"T{i}" for i in range(16)]
    raw = " t0,," + ",".join(peers)
    assert sanitize_peer_list(raw, max_peers=15) == tuple(peers[:15])


def test_invalid_peer_rejected():
    with pytest.raises(ValuationError, match="Invalid peer"):
        sanitize_peer_list("ABC,=1+2")


def test_financials_require_dividends_and_bypass_dcf():
    bank = {"sector": "Financial Services"}
    with pytest.raises(ValuationError, match="positive dividend"):
        validate_company(bank, pd.DataFrame())
    assert validate_company({**bank, "dividendRate": 1}, pd.DataFrame()) == "DDM"


def test_corporate_routes_to_dcf_with_null_industry():
    info = {"industry": None, "sharesOutstanding": 100}
    assert validate_company(info, pd.DataFrame({"Free Cash Flow": [10]})) == "DCF"


@pytest.mark.parametrize("latest", [0, -1])
def test_prior_positive_cash_flow_cannot_mask_latest_loss(latest):
    data = pd.DataFrame({"Free Cash Flow": [100, latest]})
    with pytest.raises(ValuationError, match="non-positive"):
        validate_company({"sharesOutstanding": 100}, data)


def test_etf_rejected_before_model_selection():
    with pytest.raises(ValuationError, match="Asset type"):
        validate_company({"quoteType": "ETF"}, pd.DataFrame())
