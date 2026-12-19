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
