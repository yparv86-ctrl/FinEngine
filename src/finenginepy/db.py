import re
import time
import pandas as pd
import streamlit as st
from supabase import Client, create_client

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 30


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


def require_auth():
    """
    Server-side authentication gate with brute-force throttling, JWT verification,
    and an institutional glassmorphic login portal.
    """
    if "failed_login_count" not in st.session_state:
        st.session_state["failed_login_count"] = 0
    if "lockout_until" not in st.session_state:
        st.session_state["lockout_until"] = 0.0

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
                    email = st.text_input("Work Email", key="login_email", placeholder="analyst@firm.com").strip()
                    password = st.text_input("Password", type="password", key="login_password")

                    now = time.time()
                    remaining_lock = int(st.session_state["lockout_until"] - now)

                    if remaining_lock > 0:
                        st.error(
                            f"Security Lockout: Too many failed attempts. Please wait {remaining_lock}s before retrying."
                        )
                    elif st.button("Sign In to Terminal", type="primary", use_container_width=True, key="login_btn"):
                        if not email or not password:
                            st.warning("Please enter both your email address and password.")
                        elif not EMAIL_REGEX.match(email):
                            st.warning("Please enter a valid email address format.")
                        else:
                            try:
                                client = get_scoped_client()
                                res = client.auth.sign_in_with_password({"email": email, "password": password})
                                if res and res.user and res.session:
                                    st.session_state["failed_login_count"] = 0
                                    st.session_state["lockout_until"] = 0.0
                                    st.session_state["user"] = res.user
                                    st.session_state["supabase_session"] = res.session
                                    st.rerun()
                                else:
                                    raise ValueError("Invalid session response")
                            except Exception:
                                st.session_state["failed_login_count"] += 1
                                attempts_left = MAX_LOGIN_ATTEMPTS - st.session_state["failed_login_count"]
                                if attempts_left <= 0:
                                    st.session_state["lockout_until"] = time.time() + LOCKOUT_SECONDS
                                    st.session_state["failed_login_count"] = 0
                                    st.error(
                                        f"Maximum login attempts exceeded. Terminal locked for {LOCKOUT_SECONDS} seconds."
                                    )
                                else:
                                    st.error(
                                        f"Authentication failed: Invalid email or password ({attempts_left} attempts remaining)."
                                    )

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
                                    err_msg = str(exc).lower()
                                    print(f"[Auth Debug] Sign-up error: {exc}")
                                    if "rate limit" in err_msg or "too many requests" in err_msg:
                                        st.error(
                                            "Registration temporarily rate-limited by Supabase email service. "
                                            "Wait a few minutes or disable 'Confirm email' in Supabase Auth settings."
                                        )
                                    elif "already registered" in err_msg or "already exists" in err_msg:
                                        st.error(
                                            "This email is already registered. Switch to the Sign In tab to authenticate."
                                        )
                                    elif "connect" in err_msg or "timeout" in err_msg or "name or service" in err_msg:
                                        st.error(
                                            "Database unreachable. Verify your Supabase project is active (not paused)."
                                        )
                                    else:
                                        st.error(
                                            "Account registration could not be completed. Check your terminal logs for details."
                                        )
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
        for key in ("user", "supabase_session", "scoped_supabase_client", "valuation_active"):
            st.session_state.pop(key, None)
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