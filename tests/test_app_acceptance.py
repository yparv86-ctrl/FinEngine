from io import BytesIO
from unittest.mock import Mock
from openpyxl import load_workbook
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from finenginepy import pipeline, data_fetcher, db
import yfinance


@pytest.mark.parametrize("sector", ["Technology", "Financial Services"])
def test_terminal_reruns(monkeypatch, sector):
    log = Mock()
    for name, fn in [("init_db",lambda: None), ("require_auth",lambda: None), ("log_valuation",log)]:
        monkeypatch.setattr(db,name,fn)
    info = dict(currentPrice=80,totalCash=10,totalDebt=20,sharesOutstanding=10,marketCap=800,
                sector=sector,dividendRate=4,beta=1)
    inc=pd.DataFrame({2025: {"EBIT":100,"Revenue":800,"Net Income":80}})
    cf=pd.DataFrame({2025: {"Free Cash Flow":60,"Depreciation And Amortization":12,
                             "Capital Expenditure":-20,"Change In Working Capital":-4}})
    monkeypatch.setattr(data_fetcher,"fetch_raw_data",lambda _: (inc,pd.DataFrame(),cf,info))
    monkeypatch.setattr(yfinance,"Ticker",lambda _: Mock(info=info,history=lambda **kw:pd.DataFrame()))
    def checked_pdf(**kwargs):
        content = original_pdf(**kwargs)
        assert content.startswith(b"%PDF-") and content.rstrip().endswith(b"%%EOF")
        offset = int(content.split(b"startxref")[-1].split()[0])
        assert content[offset:].startswith(b"xref")
        return content

    def checked_workbook(**kwargs):
        content = original_workbook(**kwargs)
        workbook = load_workbook(BytesIO(content))
        assert len(workbook.sheetnames) == 4
        workbook.close()
        return content

    original_pdf = pipeline.generate_pdf_bytes
    original_workbook = pipeline.generate_excel_workbook
    monkeypatch.setattr(pipeline, "generate_pdf_bytes", checked_pdf)
    monkeypatch.setattr(pipeline, "generate_excel_workbook", checked_workbook)
    import streamlit as st
    st.cache_data.clear()
    app=AppTest.from_file("../app.py",default_timeout=15).run()
    app.button[0].click().run()
    assert not app.exception and not app.error
    assert len(app.get("download_button")) == 2
    log.assert_called_once()
    app.slider[0].set_value(.09).run()
    assert len(app.get("download_button")) == 2 and not app.error
    log.assert_called_once()
    for index in range(2):
        app.download_button[index].click().run()
        assert not app.exception and not app.error and len(app.download_button) == 2
        log.assert_called_once()
    app.text_input[0].set_value("INVALID!").run()
    app.button[0].click().run()
    assert app.error
    log.assert_called_once()
    batch = AppTest.from_file("../pages/2_Batch_Screener.py").run()
    batch.text_area[0].set_value("AAPL,invalid!,MSFT")
    batch.button[0].click().run()
    assert not batch.error and not batch.exception
    assert len(batch.session_state["screener_results_df"]) == 2
    assert len(batch.session_state["screener_skipped"]) == 1
    assert len(batch.download_button) == 1


def test_ledger_csv_and_feedback(monkeypatch):
    monkeypatch.setattr(db, "init_db", lambda: None)
    monkeypatch.setattr(db, "require_auth", lambda: None)
    history = pd.DataFrame([dict(ticker="AAPL", verdict="UNDERVALUED", spread_pct=10)])
    monkeypatch.setattr(db, "get_valuation_history", lambda: history)
    app = AppTest.from_file("../pages/1_Audit_Ledger.py").run()
    assert not app.error and not app.exception
    assert app.download_button[0].label == "Export Audit Ledger (.csv)"
    assert app.get("link_button")[0].proto.url.startswith("https://github.com/yparv86-ctrl/FinEngine/issues/new?")
