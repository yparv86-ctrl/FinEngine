import pytest

from finenginepy.guards import ValuationError
from finenginepy.scenarios import implied_fcff_growth, residual_income


def test_residual_clean_surplus():
    value, schedule = residual_income(100, .20, .5, .10, 2)
    assert value == pytest.approx(100 + 10/1.1 + 11/1.21)
    assert schedule[-1][-1] == pytest.approx(121)
    assert residual_income(100, .1, .4, .1, 5)[0] == pytest.approx(100)


def test_reverse_growth_and_bridge():
    # Flat FCFF of 100 forever at 10% implies EV 1000, equity 850.
    assert implied_fcff_growth(85, 100, 200, 50, 10, .1, 0, 10) == pytest.approx(0)
    # One forecast year at 20%, then flat: (120 + 1200)/1.1 = 1200.
    assert implied_fcff_growth(120, 100, 0, 0, 10, .1, 0, 1) == pytest.approx(.2)


@pytest.mark.parametrize("terminal", [.1, .11, float("nan")])
def test_invalid_terminal(terminal):
    with pytest.raises(ValuationError):
        implied_fcff_growth(100, 100, 0, 0, 10, .1, terminal, 5)


def test_unreachable_price():
    with pytest.raises(ValuationError, match="No solution"):
        implied_fcff_growth(1e9, 1, 0, 0, 10, .1, 0, 5)


def test_scenario_page_currency_and_outputs(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from finenginepy import db
    monkeypatch.setattr(db, "init_db", lambda: None)
    monkeypatch.setattr(db, "require_auth", lambda: None)
    page = AppTest.from_file("../pages/3_Research_Scenarios.py").run()
    page.selectbox[0].select("NSE").run()
    page.button[-1].click().run()
    assert not page.exception and page.metric[0].value.startswith("INR ")
    page.radio[0].set_value("Reverse DCF").run()
    page.button[-1].click().run()
    assert not page.exception and page.metric[0].label == "Implied annual FCFF growth"


def test_rupee_dcf_units_and_constant_cash_flow(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from finenginepy import db
    monkeypatch.setattr(db, "init_db", lambda: None)
    monkeypatch.setattr(db, "require_auth", lambda: None)
    page = AppTest.from_file("../pages/3_Research_Scenarios.py").run()
    page.selectbox[0].select("NSE").run()
    page.radio[0].set_value("Three-stage DCF").run()
    for field in page.number_input:
        if field.label in ("Initial FCFF growth (%)", "Perpetual growth (%)"):
            field.set_value(0.0)
    page.button[-1].click().run()
    assert not page.exception
    assert page.metric[0].value == "INR 100.00"
    assert page.dataframe[0].value["Projected FCFF (INR crore)"].tolist() == [100] * 10
    assert page.dataframe[1].value.loc["Enterprise value"].iloc[0] == pytest.approx(1000)
