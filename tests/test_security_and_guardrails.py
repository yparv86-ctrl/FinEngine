"""Offline regression checks for input validation, valuation and login limits."""

import pandas as pd
import pytest

from finenginepy import comps
from finenginepy.db import _RateLimiter
from finenginepy.dcf_model import get_wacc_breakdown, run_dcf_valuation
from finenginepy.guards import (
    ValuationError,
    sanitize_peer_list,
    sanitize_ticker,
    validate_company,
)


@pytest.mark.parametrize("symbol", ["AAPL", "BRK-B"])
def test_valid_ticker(symbol):
    assert sanitize_ticker(f" {symbol.lower()} ") == symbol


@pytest.mark.parametrize("raw", ["<script>alert(1)</script>", "A' OR 1=1", "A;DROP", "ABCDEFGHIJK", "", "  "])
def test_invalid_ticker_never_echoed(raw):
    with pytest.raises(ValuationError, match="Invalid ticker format") as error:
        sanitize_ticker(raw)
    if raw.strip():
        assert raw not in str(error.value)
        assert raw.upper() not in str(error.value)


def test_peer_cap_counts_distinct_normalized_symbols():
    assert sanitize_peer_list(" aapl, AAPL, ,BRK-B, MSFT", max_peers=2) == ("AAPL", "BRK-B")
    with pytest.raises(ValuationError, match="Invalid peer"):
        sanitize_peer_list("AAPL, BAD!, MSFT")


@pytest.mark.parametrize(("metadata", "fcf", "reason"), [
    ({"quoteType": "ETF"}, 10, "Asset type"),
    ({"quoteType": "INDEX"}, 10, "Asset type"),
    ({"sector": "Financial Services", "dividendRate": 0}, 10, "positive dividend"),
    ({}, -1, "non-positive"),
    ({}, 0, "non-positive"),
    ({"sharesOutstanding": 0}, 10, "outstanding share count"),
])
def test_company_halts(metadata, fcf, reason):
    with pytest.raises(ValuationError, match=reason):
        validate_company({"sharesOutstanding": 10, **metadata}, pd.DataFrame({"FCFF": [12, fcf]}))


def test_null_metadata():
    info = {"sector": None, "industry": None, "sharesOutstanding": 10}
    assert validate_company(info, pd.DataFrame({"FCFF": [12]})) == "DCF"


def test_wacc_weights_and_capm():
    info = {"marketCap": 800, "totalDebt": 200, "beta": 1.2}
    macro = {"risk_free_rate": .04, "equity_risk_premium": .05, "default_tax_rate": .20}
    result = get_wacc_breakdown(info, macro)
    assert result["weight_equity"] == pytest.approx(.8)
    assert result["weight_debt"] == pytest.approx(.2)
    assert result["cost_of_equity"] == pytest.approx(.10)
    assert result["wacc"] == pytest.approx(.8 * .10 + .2 * .0485 * .8)


def _dcf(**kwargs):
    return run_dcf_valuation(
        clean_data=pd.DataFrame({"FCFF": [90e6, 100e6]}),
        info={"totalCash": 50e6, "sharesOutstanding": 10e6},
        macro={}, market_cap=800e6, total_debt=200e6, **kwargs,
    )


def test_growth_sliders_and_wacc_floor():
    base = _dcf(wacc=.09, high_growth_rate=.08, perpetual_growth_rate=.025)
    assert isinstance(base, float)
    for growth, terminal in [(.12, .025), (.08, .03)]:
        higher = _dcf(wacc=.09, high_growth_rate=growth, perpetual_growth_rate=terminal)
        assert isinstance(higher, float) and higher > base
    floored = _dcf(wacc=.01, perpetual_growth_rate=.03)
    assert floored == pytest.approx(_dcf(wacc=.04, perpetual_growth_rate=.03))


def test_discounted_cash_flow_bridge():
    result = _dcf(wacc=.09, return_details=True)
    assert isinstance(result, tuple)
    price, schedule, bridge = result
    assert len(schedule) == 10
    terminal = schedule["Projected FCF ($B)"].iloc[-1] * 1e9 * 1.025 / (.09 - .025)
    ev = schedule["PV of FCF ($B)"].sum() * 1e9 + terminal / 1.09**10
    assert bridge["enterprise_value"] == pytest.approx(ev)
    assert bridge["net_debt"] == pytest.approx(150e6)
    assert bridge["equity_value"] == pytest.approx(ev - 150e6)
    assert price == pytest.approx((ev - 150e6) / 10e6)


def test_peer_ev_ebitda_subtracts_net_debt(monkeypatch):
    # Current EV = 80 x 10 + 250 - 50 = 1,000. Peer median implies EV of 1,200.
    target = {"currentPrice": 80, "marketCap": 800, "totalDebt": 250,
              "totalCash": 50, "sharesOutstanding": 10, "ebitda": 100,
              "enterpriseValue": 1000, "enterpriseToEbitda": 10}

    def multiples(ticker, preloaded_info=None):
        return {"Ticker": ticker, "Price": 80, "EV/EBITDA": {"TGT": 10, "AAA": 11, "BBB": 13}[ticker],
                "Trailing P/E": float("nan"), "Forward P/E": float("nan"), "P/FCF": float("nan")}

    monkeypatch.setattr(comps, "_extract_multiples", multiples)
    _, summary = comps.run_peer_comps("TGT", target, ["AAA", "BBB"])
    assert summary["medians"]["EV/EBITDA"] == 12
    assert summary["implied_relative_price"] == pytest.approx((1200 - 200) / 10)


@pytest.mark.parametrize(("override", "expected"), [
    ({}, 115.0),  # Average of $130 from net cash and $100 from P/E.
    ({"totalDebt": None}, 100.0),
    ({"totalCash": float("nan")}, 100.0),
    ({"sharesOutstanding": 0}, 100.0),
    ({"ebitda": -1}, 100.0),
])
def test_peer_net_cash_and_incomplete_bridge(monkeypatch, override, expected):
    target = {"totalDebt": 0, "totalCash": 100, "sharesOutstanding": 10, "ebitda": 100, **override}

    def multiples(ticker, preloaded_info=None):
        return {"Ticker": ticker, "Price": 80, "EV/EBITDA": 10 if ticker == "TGT" else 12,
                "Trailing P/E": 8 if ticker == "TGT" else 10,
                "Forward P/E": float("nan"), "P/FCF": float("nan")}

    monkeypatch.setattr(comps, "_extract_multiples", multiples)
    _, summary = comps.run_peer_comps("TGT", target, ["AAA"])
    assert summary["implied_relative_price"] == pytest.approx(expected)


def test_login_lockout_isolation_and_success(tmp_path):
    limiter = _RateLimiter(tmp_path / "limits.sqlite3", lambda: 100)
    first, second = "one@example.org", "two@example.org"

    def attempt(email, success=False):
        token = limiter.begin_login(email)
        assert token
        limiter.finish_login(email, token, success)

    for _ in range(5):
        attempt(first)
    assert not limiter.begin_login(first.upper())
    for _ in range(4):
        attempt(second)
    attempt(second.upper(), success=True)
    for _ in range(5):
        attempt(second)
    assert not limiter.begin_login(second)
    assert not limiter.begin_login(first)


@pytest.mark.parametrize(("primary", "history", "expected"), [
    (None, 120, 120), (100, 120, 100), (float("nan"), 120, 120),
    (0, None, None), ("invalid", float("inf"), None),
])
def test_share_count_from_provider(monkeypatch, primary, history, expected):
    from types import SimpleNamespace
    from finenginepy import data_fetcher

    statement = pd.DataFrame({"year": [10]}, index=["Free Cash Flow"])
    stock = SimpleNamespace(financials=statement, balance_sheet=statement,
                            cashflow=statement, info={"sharesOutstanding": primary},
                            fast_info={"shares": history})
    monkeypatch.setattr(data_fetcher.yf, "Ticker", lambda symbol: stock)
    *_, info = data_fetcher.fetch_raw_data("MSFT")
    clean = pd.DataFrame({"FCFF": [10]})
    if expected is None:
        with pytest.raises(ValuationError, match="outstanding share count"):
            validate_company(info, clean)
    else:
        assert info["sharesOutstanding"] == expected
        assert validate_company(info, clean) == "DCF"
