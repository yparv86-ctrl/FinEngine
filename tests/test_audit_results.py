import socket
from unittest.mock import Mock
import pytest
from finenginepy.audit_results import Result, denied_attempt, exit_status, isolation

@pytest.mark.parametrize("exc", [TimeoutError(), socket.gaierror(), RuntimeError("500"), ValueError("invalid login")])
def test_operational_errors(exc):
    assert denied_attempt(Mock(side_effect=exc), control=True) == Result.ERROR

def test_denial_and_controls():
    exc = RuntimeError()
    exc.code = "42501"
    assert denied_attempt(Mock(side_effect=exc), control=True) == Result.PASS
    assert denied_attempt(lambda: [1], control=True) == Result.FAIL
    assert denied_attempt(lambda: [], filtered=True, control=True) == Result.PASS
    assert denied_attempt(lambda: [], filtered=True) == Result.SKIP
    assert isolation("a","b",True,True,True) == Result.FAIL
    assert isolation("a","a",True,False,True) == Result.SKIP
    assert isolation("a","b",True,False,True) == Result.PASS
    assert exit_status([Result.PASS,Result.SKIP]) == 1
