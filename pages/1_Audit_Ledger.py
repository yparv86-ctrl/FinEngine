from datetime import datetime
import sys
from urllib.parse import urlencode

sys.path.append("src")

import pandas as pd
import streamlit as st

from finenginepy.db import (
    clear_valuation_history,
    get_valuation_history,
    init_db,
    require_auth,
)

# MUST BE THE FIRST STREAMLIT COMMAND
st.set_page_config(
    page_title="Audit Ledger | FinEngine",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Verify HTTPS database configuration at startup
init_db()


def _safe_csv_bytes(df: pd.DataFrame) -> bytes:
    """Exports the ledger to CSV while neutralizing Excel/CSV formula injection."""
    safe_df = df.copy()
    for col in safe_df.select_dtypes(include=["object", "string"]).columns:
        safe_df[col] = safe_df[col].apply(
            lambda v: f"'{v}"
            if isinstance(v, str) and v and v[0] in ("=", "+", "-", "@", "\t", "\r")
            else v
        )
    return safe_df.to_csv(index=False).encode("utf-8")


# --- Private Wealth Gold Glassmorphism & Typography ---
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif !important;
    }

    .stApp {
        background: radial-gradient(circle at 15% 10%, rgba(245, 158, 11, 0.06), transparent 38%),
                    radial-gradient(circle at 85% 20%, rgba(156, 163, 175, 0.04), transparent 42%),
                    #0C0C0E !important;
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    [data-testid="stSidebar"] {
        background: rgba(22, 22, 26, 0.85) !important;
        backdrop-filter: blur(16px) !important;
        -webkit-backdrop-filter: blur(16px) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.06) !important;
    }

    [data-testid="stMetric"] {
        background: linear-gradient(135deg, rgba(22, 22, 26, 0.92) 0%, rgba(22, 22, 26, 0.65) 100%) !important;
        border: 1px solid rgba(255, 255, 255, 0.07) !important;
        border-top: 1px solid rgba(245, 158, 11, 0.45) !important;
        padding: 16px 20px !important;
        border-radius: 12px !important;
    }

    [data-testid="stMetricValue"] {
        font-family: 'JetBrains Mono', monospace !important;
        font-variant-numeric: tabular-nums !important;
        color: #F9FAFB !important;
        font-weight: 700 !important;
    }

    [data-testid="stDataFrame"], [data-testid="stVerticalBlockBorderWrapper"] {
        font-family: 'JetBrains Mono', monospace !important;
        font-variant-numeric: tabular-nums !important;
        background: rgba(22, 22, 26, 0.72) !important;
        backdrop-filter: blur(12px) !important;
        border: 1px solid rgba(255, 255, 255, 0.07) !important;
        border-radius: 12px !important;
    }

    button[kind="primary"] {
        background: linear-gradient(135deg, #F59E0B 0%, #D97706 100%) !important;
        color: #0C0C0E !important;
        font-weight: 700 !important;
        border: none !important;
        border-radius: 8px !important;
    }
    </style>
""", unsafe_allow_html=True)

st.markdown("""
    <h1 style="margin-bottom: 0px; font-weight: 700; letter-spacing: -0.5px;">
        FinEngine <span style="color: #F59E0B; font-weight: 400;">| Valuation Audit Ledger</span>
    </h1>
    <p style="color: #9CA3AF; font-size: 1.0rem; margin-top: 4px; margin-bottom: 24px;">
        RLS-isolated cloud history of your authenticated intrinsic valuation runs.
    </p>
""", unsafe_allow_html=True)

# Server-Side Authentication Gate
require_auth()


with st.sidebar.expander("Submit Feedback / Report Bug"):
    st.caption("GitHub issues are public. Leave out credentials, account details and portfolio data.")
    try:
        # Only fixed, bounded values enter the URL. Users write their report on GitHub.
        report_type = st.radio("Report type", ("Feedback", "Bug report"), horizontal=True)
        template = (
            "Steps to reproduce\n\nExpected result\n\nActual result"
            if report_type == "Bug report" else "What would you like to improve and why?"
        )
        query = urlencode({"title": f"[{report_type}] Audit Ledger — ", "body": template})
        st.link_button(
            "Draft on GitHub", f"https://github.com/yparv86-ctrl/FinEngine/issues/new?{query}",
            type="primary", use_container_width=True,
        )
    except Exception:
        st.markdown("[Open GitHub Issues](https://github.com/yparv86-ctrl/FinEngine/issues)")

if "confirm_purge_ledger" not in st.session_state:
    st.session_state["confirm_purge_ledger"] = False

try:
    history_df = get_valuation_history()
except Exception:
    st.error(
        "Unable to retrieve your cloud audit ledger. "
        "Please sign out and sign back in to refresh your session token."
    )
    st.stop()

if not history_df.empty:
    # --- Ledger Summary KPIs ---
    total_runs = len(history_df)
    unique_tickers = int(history_df["ticker"].nunique())
    undervalued_runs = int((history_df["verdict"] == "UNDERVALUED").sum())
    avg_spread = float(history_df["spread_pct"].mean())

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Logged Valuations", f"{total_runs}")
    k2.metric("Unique Equities", f"{unique_tickers}")
    k3.metric("Undervalued Signals", f"{undervalued_runs} / {total_runs}")
    k4.metric("Mean Implied Spread", f"{avg_spread:+.1f}%")

    st.divider()

    # --- Interactive Ledger Table & Filters ---
    with st.container(border=True):
        f_col1, f_col2 = st.columns([1.2, 1])
        with f_col1:
            ticker_options = ["All Tickers"] + sorted(history_df["ticker"].unique().tolist())
            selected_ticker = st.selectbox("Filter by Ticker", ticker_options)
        with f_col2:
            selected_verdict = st.selectbox("Filter by Verdict", ["All Verdicts", "UNDERVALUED", "OVERVALUED"])

        filtered_df = history_df.copy()
        if selected_ticker != "All Tickers":
            filtered_df = filtered_df[filtered_df["ticker"] == selected_ticker]
        if selected_verdict != "All Verdicts":
            filtered_df = filtered_df[filtered_df["verdict"] == selected_verdict]

        filtered_df["Currency"] = filtered_df.get("model_type", pd.Series(index=filtered_df.index, dtype=str)).map({"INR_DCF": "INR", "DCF": "USD", "DDM": "USD"}).fillna("Unspecified")
        display_df = filtered_df.rename(columns={
            "timestamp": "Timestamp (UTC)",
            "ticker": "Ticker",
            "model_type": "Model",
            "market_price": "Market Price",
            "intrinsic_value": "Intrinsic Value",
            "discount_rate": "Discount Rate",
            "spread_pct": "Spread (%)",
            "verdict": "Verdict",
        })

        if not display_df.empty:
            st.dataframe(
                display_df.style.format(
                    {
                        "Market Price": "{:,.2f}",
                        "Intrinsic Value": "{:,.2f}",
                        "Discount Rate": "{:.2%}",
                        "Spread (%)": "{:+.1f}%",
                    },
                    na_rep="—",
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.caption("No records match the active filter criteria.")

        st.divider()

        # --- Actions: Formula-Safe CSV Export & Two-Step Purge Guardrail ---
        act_col1, act_col2, _ = st.columns([1.2, 1.2, 2.6])
        with act_col1:
            st.download_button(
                label="Export Audit Ledger (.csv)",
                data=_safe_csv_bytes(display_df),
                file_name=f"FinEngine_Audit_Ledger_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with act_col2:
            if not st.session_state["confirm_purge_ledger"]:
                if st.button("Purge Audit Ledger", type="secondary", use_container_width=True):
                    st.session_state["confirm_purge_ledger"] = True
                    st.rerun()

        if st.session_state["confirm_purge_ledger"]:
            st.warning(
                "Destructive Action: This will permanently delete all valuation records "
                "stored under your account in Supabase."
            )
            c_yes, c_no, _ = st.columns([1.2, 1, 2.8])
            with c_yes:
                if st.button("Confirm Permanent Purge", type="primary", use_container_width=True):
                    try:
                        clear_valuation_history()
                        st.session_state["confirm_purge_ledger"] = False
                        st.rerun()
                    except Exception:
                        st.error("Could not purge ledger. Please verify your session and try again.")
            with c_no:
                if st.button("Cancel", type="secondary", use_container_width=True):
                    st.session_state["confirm_purge_ledger"] = False
                    st.rerun()
else:
    with st.container(border=True):
        st.caption(
            "No historical valuations logged under this account yet. "
            "Run a valuation on the main terminal to populate your ledger."
        )