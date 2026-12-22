from datetime import datetime
import html
from io import BytesIO
import sys
from urllib.parse import urlencode

sys.path.append("src")

import numpy as np
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd
import streamlit as st
import yfinance as yf

from finenginepy.data_fetcher import clean_financials, fetch_raw_data
from finenginepy.db import init_db, require_auth
from finenginepy.dcf_model import (
    calculate_wacc,
    load_macro_assumptions,
    run_dcf_valuation,
)
from finenginepy.ddm_model import run_ddm_valuation
from finenginepy.guards import (
    ValuationError,
    sanitize_ticker,
    validate_company,
)

# MUST BE THE FIRST STREAMLIT COMMAND
st.set_page_config(
    page_title="FinEngine | Batch Alpha Screener",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Verify HTTPS database configuration
init_db()

MAX_BATCH_TICKERS = 15

PRESET_BASKETS = {
    "Mega-Cap Tech": "AAPL, MSFT, GOOG, NVDA, META, ORCL",
    "US Financial Institutions": "JPM, BAC, WFC, GS, MS",
    "Defensive Blue Chips": "PG, KO, PEP, WMT, COST, JNJ",
    "Custom Basket": "",
}


@st.cache_data(ttl=1800, max_entries=100)
def fetch_live_treasury_yield(fallback_rate: float = 0.042) -> tuple[float, bool]:
    """Fetches the live 10-Year US Treasury Note yield (^TNX) via yfinance."""
    try:
        tnx = yf.Ticker("^TNX")
        hist = tnx.history(period="5d")
        if not hist.empty and "Close" in hist.columns:
            latest_yield = float(hist["Close"].dropna().iloc[-1]) / 100.0
            if 0.005 < latest_yield < 0.15:
                return latest_yield, True
    except Exception:
        pass
    return fallback_rate, False


@st.cache_data(ttl=3600, max_entries=100)
def load_and_cache_ticker(ticker: str) -> tuple[dict, pd.DataFrame]:
    fetched = fetch_raw_data(ticker)
    if fetched is None:
        raise ValuationError(f"Market data feed unavailable for {ticker}.")
    inc, bal, cf, info = fetched
    clean_data = clean_financials(inc, bal, cf, load_macro_assumptions()["default_tax_rate"])
    return info, clean_data


def _safe_excel_text(value: object) -> str:
    """Neutralizes spreadsheet formula injection (CSV/Excel injection) on untrusted strings."""
    text = str(value).strip() if value is not None else "—"
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def generate_batch_excel_bytes(results_df: pd.DataFrame) -> bytes:
    """Generates a styled, formula-safe Batch Alpha Matrix (.xlsx) 100% in memory."""
    output = BytesIO()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M UTC")

    banner_fill = PatternFill(start_color="16161A", end_color="16161A", fill_type="solid")
    header_fill = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
    zebra_fill = PatternFill(start_color="F9FAFB", end_color="F9FAFB", fill_type="solid")
    green_fill = PatternFill(start_color="ECFDF5", end_color="ECFDF5", fill_type="solid")
    red_fill = PatternFill(start_color="FEF2F2", end_color="FEF2F2", fill_type="solid")

    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    bold_font = Font(name="Calibri", size=10, bold=True, color="111827")
    regular_font = Font(name="Calibri", size=10, bold=False, color="111827")
    green_font = Font(name="Calibri", size=10, bold=True, color="065F46")
    red_font = Font(name="Calibri", size=10, bold=True, color="991B1B")

    thin_side = Side(style="thin", color="D1D5DB")
    amber_side = Side(style="medium", color="F59E0B")
    grid_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    header_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=amber_side)

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        wb = writer.book
        ws = wb.create_sheet(title="Alpha Matrix")

        max_col = len(results_df.columns)
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)

        t_cell = ws.cell(row=1, column=1, value="FINENGINE  |  MULTI-ASSET BATCH ALPHA SCREENER")
        t_cell.font = Font(name="Calibri", size=13, bold=True, color="F9FAFB")
        t_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)

        s_cell = ws.cell(
            row=2,
            column=1,
            value=f"Ranked by Implied Intrinsic Value Spread (%)  •  Generated {timestamp}",
        )
        s_cell.font = Font(name="Calibri", size=9, italic=True, color="F59E0B")
        s_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)

        for r in (1, 2):
            for c_idx in range(1, max_col + 1):
                c = ws.cell(row=r, column=c_idx)
                c.fill = banner_fill
                if r == 2:
                    c.border = Border(bottom=amber_side)

        ws.row_dimensions[1].height = 24
        ws.row_dimensions[2].height = 18
        ws.row_dimensions[3].height = 10

        text_cols = {"Ticker", "Company", "Sector", "Model", "Verdict"}
        for c_idx, col_name in enumerate(results_df.columns, start=1):
            hc = ws.cell(row=4, column=c_idx, value=str(col_name))
            hc.fill = header_fill
            hc.font = header_font
            hc.border = header_border
            hc.alignment = Alignment(
                horizontal="left" if col_name in text_cols else "right",
                vertical="center",
            )
        ws.row_dimensions[4].height = 22

        for r_offset, (_, row_series) in enumerate(results_df.iterrows()):
            r_idx = 5 + r_offset
            ws.row_dimensions[r_idx].height = 20
            row_fill = zebra_fill if r_offset % 2 == 1 else None

            for c_idx, col_name in enumerate(results_df.columns, start=1):
                val = row_series[col_name]
                cell = ws.cell(row=r_idx, column=c_idx)
                cell.border = grid_border

                if col_name in text_cols:
                    safe_text = _safe_excel_text(val)
                    cell.value = safe_text
                    cell.alignment = Alignment(horizontal="left", vertical="center")
                    if col_name == "Verdict":
                        if "UNDERVALUED" in safe_text.upper():
                            cell.fill = green_fill
                            cell.font = green_font
                        else:
                            cell.fill = red_fill
                            cell.font = red_font
                    else:
                        cell.font = bold_font if col_name == "Ticker" else regular_font
                        if row_fill:
                            cell.fill = row_fill
                else:
                    if pd.notna(val) and isinstance(val, (int, float, np.number)):
                        num_val = float(val)
                        cell.alignment = Alignment(horizontal="right", vertical="center")
                        cell.font = bold_font if col_name == "Spread (%)" else regular_font
                        if row_fill:
                            cell.fill = row_fill

                        if col_name in ("Market Price", "Intrinsic Value"):
                            cell.value = num_val
                            cell.number_format = "$#,##0.00"
                        elif col_name == "Discount Rate":
                            cell.value = num_val / 100.0
                            cell.number_format = "0.00%"
                        elif col_name == "Spread (%)":
                            cell.value = num_val / 100.0
                            cell.number_format = "+0.0%;-0.0%;0.0%"
                        else:
                            cell.value = num_val
                    else:
                        cell.value = "—"
                        cell.font = regular_font
                        cell.alignment = Alignment(horizontal="center", vertical="center")
                        if row_fill:
                            cell.fill = row_fill

        # Auto-fit columns
        for col_idx in range(1, max_col + 1):
            col_letter = get_column_letter(col_idx)
            max_len = 0
            for row_idx in range(4, ws.max_row + 1):
                v = ws.cell(row=row_idx, column=col_idx).value
                if v is not None:
                    max_len = max(max_len, len(str(v)))
            ws.column_dimensions[col_letter].width = max(min(max_len + 6, 36), 15)

    return output.getvalue()


# --- Private Wealth Gold Glassmorphism ---
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap');

    html, body, [class*="css"] { font-family: 'Inter', sans-serif !important; }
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
        Batch Alpha Screener <span style="color: #F59E0B; font-weight: 400;">| Multi-Asset Scanner</span>
    </h1>
    <p style="color: #9CA3AF; font-size: 1.0rem; margin-top: 4px; margin-bottom: 24px;">
        Screen institutional equity baskets simultaneously with automated DCF/DDM routing and intrinsic spread ranking.
    </p>
""", unsafe_allow_html=True)

# Server-Side Authentication Gate
require_auth()

if st.sidebar.radio("Valuation market", ["US", "India"], key="market_True") == "India":
    from finenginepy.india_terminal import render
    render(batch=True)
    st.stop()

# --- Sidebar Controls ---
st.sidebar.header("Screener Configuration")
preset_choice = st.sidebar.selectbox("Institutional Basket Preset", list(PRESET_BASKETS.keys()))
default_basket = PRESET_BASKETS[preset_choice]

raw_basket_input = st.sidebar.text_area(
    f"Ticker Basket (comma-separated, max {MAX_BATCH_TICKERS})",
    value=default_basket,
    placeholder="e.g. AAPL, MSFT, JPM, NVDA, PG",
    height=100,
    max_chars=512,
)

use_live_tnx = st.sidebar.toggle("Use Live 10Y Treasury Yield (^TNX)", value=True)
stage1_growth = st.sidebar.slider("DCF Stage 1 Growth (Y1-Y5)", min_value=-0.05, max_value=0.30, value=0.08, step=0.01)
terminal_growth = st.sidebar.slider("Terminal Growth Rate", min_value=0.01, max_value=0.04, value=0.025, step=0.0025)
ddm_div_growth = st.sidebar.slider("DDM Dividend Growth (Financials)", min_value=0.01, max_value=0.12, value=0.06, step=0.01)

scan_btn = st.sidebar.button("Execute Batch Alpha Scan", type="primary", use_container_width=True)


with st.sidebar.expander("Submit Feedback / Report Bug"):
    st.caption("GitHub issues are public. Leave out credentials, account details and portfolio data.")
    try:
        # Only fixed, bounded values enter the URL. Users write their report on GitHub.
        report_type = st.radio("Report type", ("Feedback", "Bug report"), horizontal=True)
        template = (
            "Steps to reproduce\n\nExpected result\n\nActual result"
            if report_type == "Bug report" else "What would you like to improve and why?"
        )
        query = urlencode({"title": f"[{report_type}] Batch Screener — ", "body": template})
        st.link_button(
            "Draft on GitHub", f"https://github.com/yparv86-ctrl/FinEngine/issues/new?{query}",
            type="primary", use_container_width=True,
        )
    except Exception:
        st.markdown("[Open GitHub Issues](https://github.com/yparv86-ctrl/FinEngine/issues)")

if scan_btn:
    try:
        # Strict Regex Input Sanitization & Rate-Limit Cap (Blocks XSS & API DoS)
        sanitized_tickers: list[str] = []
        skipped_log: list[dict] = []
        for token in raw_basket_input.split(","):
            if not token.strip():
                continue
            try:
                ticker = sanitize_ticker(token)
            except ValuationError:
                skipped_log.append({"Ticker": "Invalid symbol", "Reason": "Invalid ticker format."})
                continue
            if ticker not in sanitized_tickers:
                sanitized_tickers.append(ticker)
            if len(sanitized_tickers) >= MAX_BATCH_TICKERS:
                break
        if not sanitized_tickers:
            raise ValuationError("Please enter at least one valid stock ticker to scan.")

        base_macro = load_macro_assumptions()
        macro = dict(base_macro) if isinstance(base_macro, dict) else {}
        base_rf = float(macro.get("risk_free_rate", 0.042))
        live_rf, is_live = fetch_live_treasury_yield(fallback_rate=base_rf)
        macro["risk_free_rate"] = live_rf if (use_live_tnx and is_live) else base_rf

        results_rows: list[dict] = []

        progress = st.progress(0.0, text="Initializing sanitized batch scan...")
        total_count = len(sanitized_tickers)

        for idx, raw_tkr in enumerate(sanitized_tickers):
            tkr = sanitize_ticker(raw_tkr)
            progress.progress(
                (idx + 1) / total_count,
                text=f"Evaluating {tkr} ({idx + 1}/{total_count})...",
            )
            try:
                info, clean_data = load_and_cache_ticker(tkr)
                model_route = validate_company(info, clean_data)
                current_price = float(info.get("currentPrice") or info.get("regularMarketPrice") or 0.0)
                if current_price <= 0:
                    raise ValuationError("Missing valid market price quote.")

                if model_route == "DDM":
                    ddm_res = run_ddm_valuation(
                        info,
                        macro,
                        forecast_years=5,
                        dividend_growth_rate=ddm_div_growth,
                        terminal_growth_rate=terminal_growth,
                    )
                    if ddm_res is None:
                        raise ValuationError("DDM valuation did not return a valid result.")
                    raw_val, raw_rate = ddm_res
                    intrinsic_val = float(raw_val)
                    discount_rate = float(raw_rate)
                else:
                    wacc_res = calculate_wacc(info, macro)
                    if wacc_res is None:
                        raise ValuationError("WACC calculation failed.")
                    discount_rate, mkt_cap, debt = wacc_res
                    discount_rate = max(discount_rate, terminal_growth + 0.01)
                    dcf_res = run_dcf_valuation(
                        clean_data,
                        info,
                        macro,
                        discount_rate,
                        mkt_cap,
                        debt,
                        high_growth_rate=stage1_growth,
                        perpetual_growth_rate=terminal_growth,
                        return_details=False,
                    )
                    intrinsic_val = float(dcf_res[0]) if isinstance(dcf_res, tuple) else float(dcf_res)

                spread_pct = ((intrinsic_val - current_price) / current_price) * 100.0
                verdict = "UNDERVALUED" if intrinsic_val > current_price else "OVERVALUED"

                results_rows.append({
                    "Ticker": tkr,
                    "Company": html.unescape(str(info.get("shortName") or tkr)),
                    "Sector": str(info.get("sector") or "Unknown"),
                    "Model": model_route,
                    "Market Price": current_price,
                    "Intrinsic Value": intrinsic_val,
                    "Discount Rate": discount_rate * 100.0,
                    "Spread (%)": spread_pct,
                    "Verdict": verdict,
                })
            except ValuationError as ve:
                skipped_log.append({"Ticker": tkr, "Reason": str(ve)})
            except Exception:
                skipped_log.append({
                    "Ticker": tkr,
                    "Reason": "Unable to retrieve or parse financial statements for this security.",
                })

        progress.empty()

        if results_rows:
            results_df = pd.DataFrame(results_rows).sort_values(by="Spread (%)", ascending=False).reset_index(drop=True)
        else:
            results_df = pd.DataFrame()

        st.session_state["screener_results_df"] = results_df
        st.session_state["screener_skipped"] = skipped_log
        st.session_state["screener_rf_label"] = (
            f"Live ^TNX: {macro['risk_free_rate'] * 100:.2f}%"
            if (use_live_tnx and is_live)
            else f"Static Rf: {macro['risk_free_rate'] * 100:.2f}%"
        )

    except ValuationError as ve:
        st.error(str(ve))
    except Exception:
        st.error("Batch scan aborted: Unable to process the requested ticker basket.")

# --- Render Persisted Screener Results ---
if "screener_results_df" in st.session_state:
    results_df: pd.DataFrame = st.session_state["screener_results_df"]
    skipped_log: list[dict] = st.session_state.get("screener_skipped", [])
    rf_label = html.escape(str(st.session_state.get("screener_rf_label", "")))

    if not results_df.empty:
        total_scanned = len(results_df)
        undervalued_count = int((results_df["Verdict"] == "UNDERVALUED").sum())
        top_pick = results_df.iloc[0]
        median_spread = float(results_df["Spread (%)"].median())

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Assets Valued", f"{total_scanned}")
        k2.metric("Undervalued Signals", f"{undervalued_count} / {total_scanned}")
        k3.metric("Top Alpha Pick", f"{top_pick['Ticker']}", delta=f"{top_pick['Spread (%)']:+.1f}%")
        k4.metric("Median Basket Spread", f"{median_spread:+.1f}%", delta=rf_label, delta_color="off")

        st.divider()

        with st.container(border=True):
            st.subheader("Ranked Intrinsic Alpha Matrix")
            st.dataframe(
                results_df.style.format({
                    "Market Price": "${:,.2f}",
                    "Intrinsic Value": "${:,.2f}",
                    "Discount Rate": "{:.2f}%",
                    "Spread (%)": "{:+.1f}%",
                }),
                use_container_width=True,
                hide_index=True,
            )

        excel_bytes = generate_batch_excel_bytes(results_df)
        st.download_button(
            label="Download Ranked Alpha Matrix (.xlsx)",
            data=excel_bytes,
            file_name=f"FinEngine_Batch_Screener_{datetime.now().strftime('%Y%m%d')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
    else:
        st.warning("No securities in this basket passed institutional valuation guardrails.")

    if skipped_log:
        with st.expander(f"Skipped Securities ({len(skipped_log)}) — Guardrail Audit Log"):
            st.dataframe(pd.DataFrame(skipped_log), use_container_width=True, hide_index=True)