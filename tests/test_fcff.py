import pandas as pd
import pytest
from finenginepy.data_fetcher import clean_financials
from finenginepy.dcf_model import run_dcf_valuation
from finenginepy.guards import ValuationError

@pytest.mark.parametrize("interest", [0, 10, None])
@pytest.mark.parametrize("cash,debt", [(0, 0), (0, 200), (200, 10)])
def test_unlevered_cash_flow_and_bridge(interest, cash, debt):
    inc = pd.DataFrame({2025: {"EBIT": 100, "Interest Expense": interest}})
    cf = pd.DataFrame({2025: {"Free Cash Flow": 60, "Capital Expenditure": -20,
                              "Depreciation And Amortization": 12, "Change In Working Capital": -4}})
    data = clean_financials(inc, None, cf, .2)
    assert data["FCFF"].iloc[0] == 68
    assert data["Reported FCF"].iloc[0] == 60
    price = run_dcf_valuation(data, {"sharesOutstanding": 10, "totalCash": cash}, {}, .1, 0, debt, 0, 0)
    assert price == pytest.approx((680 + cash - debt) / 10)
    missing = clean_financials(inc, None, cf.drop("Change In Working Capital"), .2)
    with pytest.raises(ValuationError):
        run_dcf_valuation(missing, {}, {}, .1, 0, debt)

@pytest.mark.parametrize("operating_interest,expected", [(10,68), (0,60), (None,None)])
def test_cfo_reconciliation_requires_classified_interest(operating_interest,expected):
    rows = {"Operating Cash Flow":80,"Capital Expenditure":-20}
    if operating_interest is not None:
        rows["Interest Paid In Operating Activities"] = operating_interest
    result = clean_financials(pd.DataFrame({2025:{"Revenue":100}}),None,pd.DataFrame({2025:rows}),.2)
    if expected is None:
        assert pd.isna(result["FCFF"].iloc[-1])
    else:
        assert result["FCFF"].iloc[-1] == expected

@pytest.mark.parametrize("baseline,shares", [(0,1),(-10,1),(100,0),(100,float("nan"))])
def test_invalid_base_or_shares(baseline,shares):
    with pytest.raises(ValuationError):
        run_dcf_valuation(pd.DataFrame({"FCFF":[baseline]}),{"sharesOutstanding":shares,"totalCash":0},{},.09,0,0)


def test_dividend_simulation_uses_five_dividends_and_year_six_perpetuity(monkeypatch):
    import numpy as np
    from finenginepy.monte_carlo import run_monte_carlo_simulation
    from unittest.mock import Mock

    generator = Mock()
    generator.normal.side_effect = lambda loc, scale, size: np.full(size, loc)
    monkeypatch.setattr(np.random, "default_rng", lambda seed: generator)
    result = run_monte_carlo_simulation(100, .1, .1, .02, 100, dividend_per_share=4)
    # Dividend growth equals discount rate for five years, so each PV is 4.
    assert result["p50_median"] == pytest.approx(5 * 4 + 4 * 1.02 / .08)
