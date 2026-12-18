"""Offline DDM regression tests using synthetic dividends."""

import pytest

from finenginepy.ddm_model import run_ddm_valuation

MACRO = {"risk_free_rate": 0.04, "equity_risk_premium": 0.05}


def test_two_stage_dividends_and_capm():
    value, rate = run_ddm_valuation(
        {"beta": 1.2, "dividendRate": 2}, MACRO, forecast_years=2,
        dividend_growth_rate=0.10, terminal_growth_rate=0.02,
    )
    assert rate == pytest.approx(0.10)
    # Growth matches discounting for two years, so each dividend has PV $2.
    assert value == pytest.approx(4 + 2 * 1.02 / 0.08)


@pytest.mark.parametrize("info", [
    {"dividendRate": 2, "trailingAnnualDividendRate": 1},
    {"dividendRate": None, "trailingAnnualDividendRate": 2},
    {"trailingEps": 8, "payoutRatio": 0.25},
])
def test_constant_growth_matches_gordon_value(info):
    value, rate = run_ddm_valuation(
        info, MACRO, dividend_growth_rate=0.03, terminal_growth_rate=0.03,
    )
    assert rate == pytest.approx(0.09)
    assert value == pytest.approx(2.06 / 0.06)


@pytest.mark.parametrize("growth", [0.09, 0.10])
def test_rejects_nonpositive_terminal_spread(growth):
    with pytest.raises(ValueError, match="strictly greater"):
        run_ddm_valuation({"dividendRate": 2}, MACRO, terminal_growth_rate=growth)


def test_no_dividend_or_positive_earnings():
    with pytest.raises(ValueError, match="zero or negative dividend"):
        run_ddm_valuation({"dividendRate": 0, "trailingEps": -1}, MACRO)
