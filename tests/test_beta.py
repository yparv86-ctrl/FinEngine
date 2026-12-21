from streamlit.testing.v1 import AppTest


def test_free_pilot_uses_entered_figures_only(monkeypatch):
    from finenginepy import db, research_page
    monkeypatch.setattr(db, "init_db", lambda: None)
    monkeypatch.setattr(db, "require_auth", lambda: None)
    def unexpected(*args, **kwargs):
        raise AssertionError("Beta contacted a market data provider")
    monkeypatch.setattr(research_page, "provider_snapshot", unexpected)
    app = AppTest.from_file("../beta_app.py").run()
    app.selectbox[0].select("NSE").run()
    app.text_input[0].set_value("RELIANCE").run()
    assert [button.label for button in app.button] == ["Calculate scenario"]
    app.radio[0].set_value("Three-stage DCF").run()
    app.button[0].click().run()
    assert not app.exception and app.metric[0].value.startswith("INR ")
    assert len(app.get("download_button")) == 1
