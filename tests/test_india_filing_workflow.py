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
def test_india_view(monkeypatch, entry, batch, tmp_path):
    from streamlit.testing.v1 import AppTest
    from finenginepy import db
    monkeypatch.setattr(db,"require_auth",lambda: None)
    monkeypatch.setattr(db,"init_db",lambda: None)
    from types import SimpleNamespace
    ledger = []
    table = Mock()
    table.insert.side_effect = lambda row: Mock(execute=lambda: ledger.append(row.copy()))
    monkeypatch.setattr(db, "_get_authed_table", lambda: table)
    save = Mock(wraps=db.log_valuation)
    monkeypatch.setattr(india,"log_valuation",save)
    monkeypatch.setattr(india,"_fetch",lambda _: statements())
    original_download = india.st.download_button
    def capture(label, data, filename, **kwargs):
        (tmp_path / filename).write_bytes(data)
        return original_download(label, data, filename, **kwargs)
    monkeypatch.setattr(india.st, "download_button", capture)
    app = AppTest.from_file(entry).run()
    app.session_state["user"] = SimpleNamespace(id="fixture-owner")
    next(r for r in app.radio if r.label=="Valuation market").set_value("India").run()
    for field, number in zip(app.number_input,[10.,0.,0.,0.]):
        field.set_value(number)
    app.button[0].click().run()
    assert not app.exception
    assert app.dataframe[0].value.iloc[0]["Intrinsic value (INR/share)"] == pytest.approx(100)
    if batch:
        with (tmp_path / "INR_batch.xlsx").open("rb") as stream:
            rows = list(load_workbook(stream, read_only=True).active.values)
            assert rows[1][0:2] == ("RELIANCE.NS", "INR")
            assert rows[1][3] == pytest.approx(100)
    else:
        with (tmp_path / "RELIANCE.NS_valuation.xlsx").open("rb") as stream:
            summary = load_workbook(stream, read_only=True)["Executive Summary"]
            assert summary["B8"].value == pytest.approx(100)
            assert summary["B9"].value == pytest.approx(.10)
        assert (tmp_path / "RELIANCE.NS_valuation.pdf").read_bytes().startswith(b"%PDF-")

        app.button[-1].click().run()
        assert len(ledger) == 1
        assert ledger[0] == dict(user_id="fixture-owner", ticker="RELIANCE.NS", model_type="INR_DCF",
                                 market_price=90, intrinsic_value=pytest.approx(100), discount_rate=.1)
        save.assert_called_once_with("RELIANCE.NS","INR_DCF",90,pytest.approx(100),.1)
