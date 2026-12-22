import pytest
from streamlit.testing.v1 import AppTest


def test_free_pilot_uses_entered_figures_only(monkeypatch):
    from finenginepy import db, research_page
    monkeypatch.setattr(db, "init_db", lambda: None)
    monkeypatch.setattr(db, "require_auth", lambda: None)
    def unexpected(*args, **kwargs):
        raise AssertionError("Beta contacted a market data provider")
    monkeypatch.setattr(research_page, "provider_snapshot", unexpected)
    workbooks = []
    download = research_page.st.download_button
    def capture(label, data, **kwargs):
        workbooks.append(data)
        return download(label, data, **kwargs)
    monkeypatch.setattr(research_page.st, "download_button", capture)
    monkeypatch.setattr(db, "log_valuation", unexpected)
    app = AppTest.from_file("../beta_app.py").run()
    app.selectbox[0].select("NSE").run()
    app.text_input[0].set_value("RELIANCE").run()
    assert [button.label for button in app.button] == ["Calculate scenario"]
    app.radio[0].set_value("Three-stage DCF").run()
    app.button[0].click().run()
    assert not app.exception and app.metric[0].value.startswith("INR ")
    assert len(app.get("download_button")) == 1

    for field in app.number_input:
        if field.label in ("Initial FCFF growth (%)", "Perpetual growth (%)"):
            field.set_value(0.)
    app.button[0].click().run()
    assert app.metric[0].value == "INR 100.00"
    next(f for f in app.number_input if f.label == "Base FCFF (INR crore)").set_value(120.)
    app.button[0].click().run()
    assert app.metric[0].value == "INR 120.00"
    assert app.dataframe[1].value.loc["Equity value"].iloc[0] == pytest.approx(1200)
    assert app.text_input[0].value == "RELIANCE"

    app.download_button[0].click().run()
    assert app.metric[0].value == "INR 120.00"
    from io import BytesIO
    from openpyxl import load_workbook
    with BytesIO(workbooks[-1]) as buf:
        wb = load_workbook(buf, read_only=True)
        assumptions = dict(wb["Assumptions"].values)
        assert assumptions["Value per share"] == pytest.approx(120)
        assert assumptions["Base FCFF in stated units"] == 120
        wb.close()
