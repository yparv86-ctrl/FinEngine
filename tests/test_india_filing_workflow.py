from io import BytesIO
from unittest.mock import Mock

import pandas as pd
import pytest
from openpyxl import load_workbook
from finenginepy import india_terminal as india
from finenginepy.guards import ValuationError
from finenginepy.india_filings import reconcile_revenue
from finenginepy.pipeline import generate_excel_workbook


def statements():
    years = pd.to_datetime(["2024-03-31", "2025-03-31"])
    income = pd.DataFrame([[914472e7, 980136e7], [100e7, 100e7]], index=["Total Revenue","EBIT"], columns=years)
    cf = pd.DataFrame([[20e7]*2, [-20e7]*2, [0]*2], index=["Depreciation And Amortization","Capital Expenditure","Change In Working Capital"], columns=years)
    info = dict(symbol="RELIANCE.NS",exchange="NSI",currency="INR",financialCurrency="INR",sharesOutstanding=10e7,currentPrice=90,totalCash=0,totalDebt=0)
    return info, income, pd.DataFrame(), cf


def test_indian_path_and_workbook(monkeypatch):
    monkeypatch.setattr(india, "_fetch", lambda _: statements())
    sym, clean, price, value = india.evaluate("RELIANCE","NSE",.1,0,0,0)
    assert value == pytest.approx(100)
    data = generate_excel_workbook(sym,"DCF",price,value,.1,pd.DataFrame(),pd.DataFrame(),clean,currency="INR")
    wb = load_workbook(BytesIO(data))
    assert "INR" in wb.worksheets[0]["A7"].value
    assert wb.worksheets[3]["B6"].value == 980136


def test_standalone_or_wrong_units_rejected():
    _, income, _, _ = statements()
    with pytest.raises(ValuationError):
        reconcile_revenue("RELIANCE.NS",income/1e7)
    with pytest.raises(ValuationError):
        reconcile_revenue("OTHER.NS",income)


@pytest.mark.parametrize("entry,batch", [("../app.py",False),("../pages/2_Batch_Screener.py",True)])
def test_india_view(monkeypatch, entry, batch):
    from streamlit.testing.v1 import AppTest
    from finenginepy import db
    monkeypatch.setattr(db,"require_auth",lambda: None)
    monkeypatch.setattr(db,"init_db",lambda: None)
    save = Mock()
    monkeypatch.setattr(india,"log_valuation",save)
    monkeypatch.setattr(india,"_fetch",lambda _: statements())
    app = AppTest.from_file(entry).run()
    next(r for r in app.radio if r.label=="Valuation market").set_value("India").run()
    for field, number in zip(app.number_input,[10.,0.,0.,0.]):
        field.set_value(number)
    app.button[0].click().run()
    assert not app.exception
    assert app.dataframe[0].value.iloc[0]["Intrinsic value (INR/share)"] == pytest.approx(100)
    if not batch:
        app.button[-1].click().run()
        save.assert_called_once_with("RELIANCE.NS","INR_DCF",90,pytest.approx(100),.1)
