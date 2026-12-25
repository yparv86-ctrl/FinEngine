import re
import time
import hashlib
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
import pandas as pd
import streamlit as st
from supabase import Client, create_client

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 300
RESET_WINDOW = 900
MAX_TRACKED_EMAILS = 10_000


class _RateLimiter:
    """Share short-lived reservations between workers on one host."""

    def __init__(self, path=None, clock=time.time):
        self.path = path or Path.home() / ".finengine" / "attempts.sqlite3"
        self.clock = clock

    def _update(self, email, action, token=None, success=False):
        key = hashlib.sha256(email.strip().lower().encode()).hexdigest()
        try:
            self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=2)) as conn, conn:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("""CREATE TABLE IF NOT EXISTS attempts (
                    account TEXT, kind TEXT, expires REAL, token TEXT, pending INTEGER,
                    PRIMARY KEY(account, kind, token))""")
                conn.execute("CREATE INDEX IF NOT EXISTS expiry ON attempts(expires)")
                now = self.clock()
                conn.execute("DELETE FROM attempts WHERE expires <= ?", (now,))
                if action == "finish":
                    if success:
                        conn.execute("""DELETE FROM attempts WHERE account=? AND kind='login'
                            AND EXISTS (SELECT 1 FROM attempts WHERE account=?
                            AND kind='login' AND token=?)""", (key, key, token))
                    else:
                        conn.execute("""UPDATE attempts SET pending=0, expires=? WHERE account=?
                            AND kind='login' AND EXISTS (SELECT 1 FROM attempts WHERE account=?
                            AND kind='login' AND token=? AND pending=1)""",
                            (now + LOCKOUT_SECONDS, key, key, token))
                    return True

                count, pending = conn.execute("SELECT count(*), max(pending) FROM attempts WHERE account=? AND kind=?",
                                     (key, action)).fetchone()
                login = action == "login"
                limit = MAX_LOGIN_ATTEMPTS if login else 3
                if pending or count >= limit:
                    return None
                if not count and conn.execute(
                    "SELECT count(DISTINCT account) FROM attempts WHERE kind=?", (action,)
                ).fetchone()[0] >= MAX_TRACKED_EMAILS:
                    return None
                # Reserve before HTTP so concurrent requests cannot exceed the cap.
                token = secrets.token_hex(16)
                expires = now + (LOCKOUT_SECONDS if login else RESET_WINDOW)
                conn.execute("INSERT INTO attempts VALUES (?,?,?,?,?)", (key, action, expires, token, int(login)))
                return token
        except (OSError, sqlite3.Error):
            print("[Auth] Rate limiter storage unavailable.")
            return None

    def begin_login(self, email):
        return self._update(email, "login")

    def finish_login(self, email, token, success):
        self._update(email, "finish", token, success)

    def allow_reset(self, email):
        return bool(self._update(email, "reset"))


@st.cache_resource
def _rate_limiter() -> _RateLimiter:
    return _RateLimiter()


def _sign_in(email: str, password: str) -> None:
    limiter = _rate_limiter()
    token = limiter.begin_login(email)
    if not token:
        st.error("Sign-in temporarily unavailable. Please try again in five minutes.")
        return

    success = False
    try:
        response = get_scoped_client().auth.sign_in_with_password({"email": email, "password": password})
        if response.user and response.session and response.session.access_token:
            st.session_state["user"] = response.user
            st.session_state["supabase_session"] = response.session
            success = True
    except Exception:
        pass
    finally:
        limiter.finish_login(email, token, success)

    if success:
        st.rerun()
    else:
        st.error("Sign-in failed. Check your email and password and try again.")


def _request_reset(email: str) -> None:
    if not EMAIL_REGEX.fullmatch(email):
        st.warning("Please enter a valid email address format.")
        return
    if _rate_limiter().allow_reset(email):
        try:
            redirect = _recovery_url()
            get_scoped_client().auth.reset_password_for_email(email, {"redirect_to": redirect})
        except RecoveryConfigError:
            print("[Auth Debug] Invalid RECOVERY_URL configuration.")
        except Exception:
            print("[Auth Debug] Password reset request failed.")
    st.info("If an account exists for that email, a password reset link has been sent.")


def _signup_error(exc: Exception) -> str:
    detail = f"{getattr(exc, 'code', '')} {getattr(exc, 'status', '')} {exc}".lower().replace("_", " ")
    if any(term in detail for term in ("429", "rate limit", "too many requests")):
        return "Too many registration requests. Please try again later."
    if any(term in detail for term in ("already registered", "already exists", "email exists")):
        return "This email is already registered. Please sign in or reset your password."
    if any(term in detail for term in (
        "paused", "unreachable", "connect", "timeout", "timed out", "name or service",
        "nodename", "unavailable", "502", "503", "504",
    )):
        return "The registration service is temporarily unavailable. Please try again later."
    return "Account registration could not be completed. Please try again later."


def _resolve_https_credentials() -> tuple[str, str]:
    """Extracts and validates Supabase credentials, strictly enforcing HTTPS/TLS."""
    raw_url = str(st.secrets["SUPABASE_URL"]).strip().strip('"').strip("'")
    key = str(st.secrets["SUPABASE_KEY"]).strip().strip('"').strip("'")

    if "supabase.com/dashboard/project/" in raw_url:
        project_id = (
            raw_url.split("supabase.com/dashboard/project/")[-1]
            .split("/")[0]
            .split("?")[0]
        )
        url = f"https://{project_id}.supabase.co"
    elif raw_url.startswith("http://"):
        raise ValueError(
            "Security Policy Violation: Insecure HTTP database connection rejected. HTTPS is required."
        )
    elif not raw_url.startswith("https://"):
        if ".supabase.co" in raw_url:
            url = f"https://{raw_url}"
        else:
            url = f"https://{raw_url}.supabase.co"
    else:
        url = raw_url.rstrip("/")

    if not url.startswith("https://") or not key:
        raise ValueError("Security Policy Violation: Invalid Supabase HTTPS configuration.")

    return url, key


def get_scoped_client() -> Client:
    """
    Returns a per-session Supabase client to prevent cross-tenant JWT token bleed
    across concurrent Streamlit users.
    """
    if "scoped_supabase_client" not in st.session_state:
        url, key = _resolve_https_credentials()
        st.session_state["scoped_supabase_client"] = create_client(url, key)
    return st.session_state["scoped_supabase_client"]


def init_db():
    """Verifies HTTPS credentials are valid at startup."""
    _resolve_https_credentials()


def _clear_account_state():
    for key in ("user", "supabase_session", "scoped_supabase_client", "valuation_active",
                "screener_results_df", "screener_skipped", "screener_rf_label", "confirm_purge_ledger"):
        st.session_state.pop(key, None)


def _get_authed_table():
    """
    Binds the current user's cryptographically signed JWT access token to their
    session-isolated PostgREST client so PostgreSQL RLS (auth.uid() = user_id) is enforced.
    """
    session = st.session_state.get("supabase_session")
    access_token = getattr(session, "access_token", None) if session else None
    if not access_token:
        raise PermissionError("Unauthorized: Active JWT session token is required.")

    client = get_scoped_client()
    expires_at = getattr(session, "expires_at", None)
    if expires_at is not None and expires_at <= time.time() + 60:
        try:
            refresh_token = getattr(session, "refresh_token", None)
            if not refresh_token:
                raise ValueError("Missing refresh token")
            refreshed = client.auth.refresh_session(refresh_token)
            updated = refreshed.session
            if not updated or not updated.access_token:
                raise ValueError("Missing refreshed session")
            access_token = updated.access_token
            st.session_state["supabase_session"] = updated
            if refreshed.user:
                st.session_state["user"] = refreshed.user
        except Exception:
            _clear_account_state()
            st.warning("Your session expired. Please sign in again.")
            st.stop()

    client.postgrest.auth(access_token)
    return client.table("audit_ledger")


def _validate_password_strength(password: str) -> str | None:
    """Enforces institutional password complexity rules on account creation."""
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not any(c.isupper() for c in password):
        return "Password must contain at least one uppercase letter."
    if not any(c.islower() for c in password):
        return "Password must contain at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return "Password must contain at least one number."
    return None


DEFAULT_RECOVERY_URL = "https://finengine-6o7kmaiw25m3fyj3xxohtk.streamlit.app/?recover=1"


class RecoveryConfigError(ValueError):
    pass


def _recovery_url() -> str:
    destination = st.secrets.get("RECOVERY_URL", DEFAULT_RECOVERY_URL)
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if not isinstance(destination, str) or not re.fullmatch(
        rf"https://(?:{label}\.)+[a-z]{{2,63}}/\?recover=1", destination, re.ASCII | re.IGNORECASE
    ):
        raise RecoveryConfigError("Invalid RECOVERY_URL configuration.")
    return destination


def _complete_recovery(token_hash, password, confirmation, legacy_confirmation=None):
    legacy_flow = legacy_confirmation is not None
    if legacy_flow:
        email, code, password, confirmation = token_hash, password, confirmation, legacy_confirmation
        if not EMAIL_REGEX.fullmatch(email) or not code.isascii() or not code.isdigit():
            return "Enter the email address and recovery code from your message."
    if password != confirmation:
        return "The passwords do not match."
    problem = _validate_password_strength(password)
    if problem:
        return problem
    try:
        # Keep compatibility for existing email/code callers; link recovery uses the scoped client.
        client = create_client(*_resolve_https_credentials()) if legacy_flow else get_scoped_client()
        payload = ({"email": email, "token": code, "type": "recovery"} if legacy_flow else
                   {"token_hash": token_hash, "type": "recovery"})
        response = client.auth.verify_otp(payload)
        if not response.session or not response.user:
            return ("The recovery code is invalid or expired. Request a new message." if legacy_flow else
                    "This password reset link is invalid or expired. Request a new one.")
        client.auth.update_user({"password": password})
    except Exception:
        return ("Password recovery could not be completed. Request a new message." if legacy_flow else
                "This password reset link is invalid or expired. Request a new one.")
    finally:
        if legacy_flow:
            try:
                client.auth.sign_out({"scope": "local"})
            except Exception:
                pass
    return None


def _recovery_gate(token_hash):
    with st.columns([1, 1.35, 1])[1]:
        with st.container(border=True):
            st.markdown(
                """
                <div style="text-align: center; padding: 6px 0 10px;">
                    <div style="display: inline-block; background: rgba(245, 158, 11, 0.12); border: 1px solid rgba(245, 158, 11, 0.35); color: #F59E0B; padding: 4px 12px; border-radius: 999px; font-size: 0.72rem; font-weight: 600; letter-spacing: 0.8px; text-transform: uppercase; margin-bottom: 10px;">
                        Private Wealth Gold
                    </div>
                    <h3 style="margin: 0; font-weight: 700; color: #F9FAFB;">Set New Password</h3>
                    <p style="color: #9CA3AF; font-size: 0.86rem; margin-top: 4px;">
                        Create a secure password for your account.
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.form("set_new_password", clear_on_submit=True):
                password = st.text_input("New password (8+ chars, upper, lower & number)", type="password")
                confirm = st.text_input("Confirm new password", type="password")
                submitted = st.form_submit_button("Update Password", type="primary", use_container_width=True)
                if submitted:
                    error = _complete_recovery(token_hash, password, confirm)
                    if error:
                        if error.startswith("This password reset link is invalid or expired."):
                            st.query_params.clear()
                        st.error(error)
                    else:
                        st.query_params.clear()
                        st.session_state["recovery_complete"] = True
                        st.rerun()
            st.caption("For informational and educational research only — not investment advice.")
    if st.session_state.pop("recovery_complete", False):
        st.success("Password updated. Sign in with your new password.")
        st.stop()
    if submitted:
        st.stop()
    if not token_hash:
        return
    st.stop()


def require_auth():
    """
    Server-side authentication gate with brute-force throttling, JWT verification,
    and an institutional glassmorphic login portal.
    """
    token_hash = st.query_params.get("token_hash")
    recovery_type = st.query_params.get("type")
    if token_hash and recovery_type == "recovery":
        _recovery_gate(token_hash)
    if st.query_params.get("recover") == "1":
        st.query_params.clear()
        _clear_account_state()
        st.session_state["recovering"] = True
        st.stop()
    if st.session_state.pop("recovery_complete", False):
        st.success("Password updated. Sign in with your new password.")
    user = st.session_state.get("user")
    session = st.session_state.get("supabase_session")

    if user is None or session is None or not getattr(session, "access_token", None):
        col1, col2, col3 = st.columns([1, 1.35, 1])
        with col2:
            with st.container(border=True):
                st.markdown(
                    """
                    <div style="text-align: center; padding-top: 6px; padding-bottom: 10px;">
                        <div style="display: inline-block; background: rgba(245, 158, 11, 0.12); border: 1px solid rgba(245, 158, 11, 0.35); color: #F59E0B; padding: 4px 12px; border-radius: 999px; font-size: 0.72rem; font-weight: 600; letter-spacing: 0.8px; text-transform: uppercase; margin-bottom: 10px;">
                            TLS 1.3 Encrypted &bull; Supabase RLS Protected
                        </div>
                        <h3 style="margin: 0; font-weight: 700; color: #F9FAFB;">Institutional Access Portal</h3>
                        <p style="color: #9CA3AF; font-size: 0.86rem; margin-top: 4px;">
                            Authenticate to access multi-asset valuation engines and your private cloud audit ledger.
                        </p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                auth_mode = st.tabs(["Sign In", "Create Account"])

                with auth_mode[0]:
                    email = st.text_input("Work Email", key="login_email", max_chars=254, placeholder="analyst@firm.com").strip()
                    password = st.text_input("Password", type="password", key="login_password")

                    if st.button("Sign In to Terminal", type="primary", use_container_width=True, key="login_btn"):
                        if not email or not password:
                            st.warning("Please enter both your email address and password.")
                        elif not EMAIL_REGEX.match(email):
                            st.warning("Please enter a valid email address format.")
                        else:
                            _sign_in(email, password)

                    with st.expander("Forgot Password?"):
                        reset_email = st.text_input("Email address", key="reset_email", max_chars=254).strip()
                        if st.button("Send password reset link", key="reset_btn"):
                            _request_reset(reset_email)

                with auth_mode[1]:
                    new_email = st.text_input("Work Email", key="signup_email", placeholder="analyst@firm.com").strip()
                    new_password = st.text_input(
                        "Password (8+ chars, upper, lower & number)",
                        type="password",
                        key="signup_password",
                    )
                    if st.button("Create Institutional Account", type="primary", use_container_width=True, key="signup_btn"):
                        if not new_email or not new_password:
                            st.warning("Please provide both a valid email address and password.")
                        elif not EMAIL_REGEX.match(new_email):
                            st.warning("Please enter a valid email address format.")
                        else:
                            pw_error = _validate_password_strength(new_password)
                            if pw_error:
                                st.warning(f"Password Policy: {pw_error}")
                            else:
                                try:
                                    client = get_scoped_client()
                                    res = client.auth.sign_up({"email": new_email, "password": new_password})
                                    if res and res.session:
                                        st.session_state["user"] = res.user
                                        st.session_state["supabase_session"] = res.session
                                        st.rerun()
                                    else:
                                        st.success("Account registered. Switch to the Sign In tab to authenticate.")
                                except Exception as exc:
                                    message = _signup_error(exc)
                                    print(f"[Auth Debug] Sign-up error: {message}")
                                    st.error(message)

                st.caption("For informational and educational research only — not investment advice.")
        st.stop()

    # Render logged-in user badge and sign-out control in the sidebar
    user_email = getattr(st.session_state["user"], "email", "Authenticated Analyst")
    st.sidebar.caption(f"Authenticated: **{user_email}**")
    if st.sidebar.button("Sign Out", use_container_width=True):
        try:
            client = get_scoped_client()
            client.auth.sign_out()
        except Exception:
            pass
        _clear_account_state()
        st.rerun()
    st.sidebar.divider()


def log_valuation(
    ticker: str,
    model_type: str,
    market_price: float,
    intrinsic_value: float,
    discount_rate: float,
):
    user = st.session_state.get("user")
    if not user or not getattr(user, "id", None):
        return

    data = {
        "user_id": user.id,
        "ticker": str(ticker).upper().strip()[:10],
        "model_type": str(model_type).upper().strip()[:10],
        "market_price": float(market_price),
        "intrinsic_value": float(intrinsic_value),
        "discount_rate": float(discount_rate),
    }
    _get_authed_table().insert(data).execute()


def get_valuation_history() -> pd.DataFrame:
    user = st.session_state.get("user")
    if not user or not getattr(user, "id", None):
        return pd.DataFrame()

    response = (
        _get_authed_table()
        .select("*")
        .eq("user_id", user.id)
        .order("created_at", desc=True)
        .execute()
    )
    data = response.data

    if not data:
        return pd.DataFrame()

    df = pd.DataFrame(data)
    df = df.rename(columns={"created_at": "timestamp"})
    df["spread_pct"] = ((df["intrinsic_value"] - df["market_price"]) / df["market_price"]) * 100
    df["verdict"] = df.apply(
        lambda row: "UNDERVALUED" if row["intrinsic_value"] > row["market_price"] else "OVERVALUED",
        axis=1,
    )
    df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.strftime("%Y-%m-%d %H:%M")

    return df[
        [
            "timestamp",
            "ticker",
            "model_type",
            "market_price",
            "intrinsic_value",
            "discount_rate",
            "spread_pct",
            "verdict",
        ]
    ]


def clear_valuation_history():
    user = st.session_state.get("user")
    if not user or not getattr(user, "id", None):
        return
    _get_authed_table().delete().eq("user_id", user.id).execute()
