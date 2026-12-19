from unittest.mock import Mock
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from finenginepy import comps, data_fetcher, db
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
    app.text_input[0].set_value("INVALID!").run()
    app.button[0].click().run()
    assert app.error
    log.assert_called_once()
