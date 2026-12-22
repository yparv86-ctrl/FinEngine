from unittest.mock import Mock
import pytest
from finenginepy import db

@pytest.mark.parametrize("case", ["success", "invalid", "expired", "provider", "mismatch", "weak"])
def test_recovery_lifecycle(case, monkeypatch):
    client = Mock()
    create = Mock(return_value=client)
    monkeypatch.setattr(db, "create_client", create)
    monkeypatch.setattr(db, "_resolve_https_credentials", lambda: ("https://example.invalid", "mock"))
    if case in ("invalid", "expired"):
        client.auth.verify_otp.side_effect = ValueError(case)
    if case == "provider":
        client.auth.update_user.side_effect = RuntimeError()
    password = "weak" if case == "weak" else "Example123"
    result = db._complete_recovery("a@example.org", "123456", password, "" if case == "mismatch" else password)
    assert (result is None) == (case == "success")
    if case in ("weak", "mismatch"):
        create.assert_not_called()
    else:
        client.auth.sign_out.assert_called_once_with({"scope": "local"})
    assert client.auth.update_user.called == (case in ("success", "provider"))


def test_recovery_clients_are_isolated_from_application_sessions(monkeypatch):
    clients = [Mock(), Mock()]
    create = Mock(side_effect=clients)
    monkeypatch.setattr(db, "create_client", create)
    monkeypatch.setattr(db, "_resolve_https_credentials", lambda: ("https://example.invalid", "mock"))
    session = {"user": object(), "scoped_supabase_client": object()}
    original = session.copy()
    monkeypatch.setattr(db.st, "session_state", session)
    for email, client in zip(("alpha@example.org", "beta@example.org"), clients):
        assert db._complete_recovery(email, "123456", "Example123", "Example123") is None
        client.auth.verify_otp.assert_called_once_with({"email": email, "token": "123456", "type": "recovery"})
        client.auth.sign_out.assert_called_once_with({"scope": "local"})
    assert session == original


def test_reset_requests_remain_neutral_on_failure_and_lockout(monkeypatch, tmp_path):
    monkeypatch.setattr(db.st, "secrets", {})
    limiter = db._RateLimiter(tmp_path / "limits")
    client = Mock()
    client.auth.reset_password_for_email.side_effect = RuntimeError()
    monkeypatch.setattr(db, "_rate_limiter", lambda: limiter)
    monkeypatch.setattr(db, "get_scoped_client", lambda: client)
    notice = Mock()
    monkeypatch.setattr(db.st, "info", notice)
    for _ in range(4):
        db._request_reset("alpha@example.org")
    assert len(set(call.args for call in notice.call_args_list)) == 1
    assert notice.call_count == 4
    assert client.auth.reset_password_for_email.call_count == 3


def test_sign_in_logout_and_recovery_gate(monkeypatch, tmp_path):
    from streamlit.testing.v1 import AppTest

    client = Mock()
    client.auth.sign_in_with_password.return_value.user.email = "alpha@example.org"
    monkeypatch.setattr(db, "get_scoped_client", lambda: client)
    monkeypatch.setattr(db, "_rate_limiter", lambda: db._RateLimiter(tmp_path / "limits"))
    app = AppTest.from_string("from finenginepy.db import require_auth\nimport streamlit as st\nrequire_auth()\nst.success('Terminal open')").run()
    app.text_input(key="login_email").set_value("alpha@example.org")
    app.text_input(key="login_password").set_value("Example123")
    app.button(key="login_btn").click().run()
    assert app.success[0].value == "Terminal open"
    app.session_state["screener_results_df"] = "previous account"
    app.sidebar.button[0].click().run()
    client.auth.sign_out.assert_called_once()
    assert "screener_results_df" not in app.session_state
    assert not app.success
    app.query_params["recover"] = "1"
    app.run()
    assert app.session_state["recovering"] and not app.query_params
    assert not app.success

@pytest.mark.parametrize("settings,expected", [
    ({}, "https://finengine-6o7kmaiw25m3fyj3xxohtk.streamlit.app/?recover=1"),
    ({"RECOVERY_URL": "https://finengine.streamlit.app/?recover=1"}, "https://finengine.streamlit.app/?recover=1"),
])
def test_reset_destination(monkeypatch, settings, expected):
    client = Mock()
    monkeypatch.setattr(db.st, "secrets", settings)
    monkeypatch.setattr(db, "_rate_limiter", Mock(return_value=Mock(allow_reset=lambda _: True)))
    monkeypatch.setattr(db, "get_scoped_client", lambda: client)
    db._request_reset("test@example.org")
    client.auth.reset_password_for_email.assert_called_once_with("test@example.org", {"redirect_to": expected})


@pytest.mark.parametrize("value", ["", None, "http://localhost:3000", "https://user@host.example/?recover=1",
                                    "https://host.example/?recover=1&redirect=other"])
def test_bad_reset_destination(monkeypatch, capsys, value):
    client = Mock()
    notice = Mock()
    monkeypatch.setattr(db.st, "secrets", {"RECOVERY_URL": value})
    monkeypatch.setattr(db.st, "info", notice)
    monkeypatch.setattr(db, "_rate_limiter", Mock(return_value=Mock(allow_reset=lambda _: True)))
    monkeypatch.setattr(db, "get_scoped_client", lambda: client)
    db._request_reset("test@example.org")
    client.auth.reset_password_for_email.assert_not_called()
    notice.assert_called_once_with("If an account exists for that email, a password reset link has been sent.")
    assert capsys.readouterr().out.strip() == "[Auth Debug] Invalid RECOVERY_URL configuration."
