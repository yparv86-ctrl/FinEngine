import subprocess
import sys

from finenginepy.db import _RateLimiter

EMAIL = "user@example.com"


def test_workers_share_login_and_reset_limits(tmp_path):
    path = tmp_path / "shared.db"
    first = _RateLimiter(path)
    token = first.begin_login(EMAIL)
    assert token
    assert all(first.allow_reset(EMAIL) for _ in range(3))
    subprocess.run([sys.executable, "-B", "-c", """
import sys
from pathlib import Path
from finenginepy.db import _RateLimiter
other = _RateLimiter(Path(sys.argv[1]))
assert not other.begin_login("USER@example.com")
assert not other.allow_reset("USER@example.com")
assert other.begin_login("other@example.com")
""", str(path)], check=True, timeout=30)
    first.finish_login(EMAIL, token, True)
    assert first.begin_login(EMAIL)
    assert not first.allow_reset(EMAIL)


def test_lockout_runs_from_last_failure(tmp_path):
    now = 0
    limiter = _RateLimiter(tmp_path / "shared.db", lambda: now)
    for now in range(5):
        token = limiter.begin_login(EMAIL)
        assert token
        limiter.finish_login(EMAIL, token, False)
    now = 303
    assert not limiter.begin_login(EMAIL)
    now = 304
    assert limiter.begin_login(EMAIL)


def test_crash_recovery_and_stale_completion(tmp_path):
    now = 0
    limiter = _RateLimiter(tmp_path / "shared.db", lambda: now)
    old = limiter.begin_login(EMAIL)
    now = 301
    assert limiter.begin_login(EMAIL)
    limiter.finish_login(EMAIL, old, True)
    assert not limiter.begin_login(EMAIL)


def test_reset_rolling_window(tmp_path):
    now = 0
    limiter = _RateLimiter(tmp_path / "shared.db", lambda: now)
    for now in (0, 10, 20):
        assert limiter.allow_reset(EMAIL)
    now = 900
    assert limiter.allow_reset(EMAIL)
    assert not limiter.allow_reset(EMAIL)


def test_unavailable_storage_blocks_requests(tmp_path):
    limiter = _RateLimiter(tmp_path)
    assert not limiter.begin_login(EMAIL)
    assert not limiter.allow_reset(EMAIL)


def test_storage_cap_expiry_and_hashed_identifiers(tmp_path, monkeypatch):
    import sqlite3
    from finenginepy import db

    monkeypatch.setattr(db, "MAX_TRACKED_EMAILS", 1)
    path = tmp_path / "limits"
    now = 0
    limiter = _RateLimiter(path, lambda: now)
    assert limiter.allow_reset(EMAIL)
    assert not limiter.allow_reset("next@example.org")
    with sqlite3.connect(path) as conn:
        account, = conn.execute("SELECT account FROM attempts").fetchone()
        assert len(account) == 64 and EMAIL not in account
    now = 901
    assert limiter.allow_reset("next@example.org")
