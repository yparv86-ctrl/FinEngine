import html
from io import BytesIO
import sys
from urllib.parse import urlencode

sys.path.append("src")

import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

from finenginepy.comps import run_peer_comps
from finenginepy.data_fetcher import clean_financials, fetch_raw_data
from finenginepy.db import init_db, log_valuation, require_auth
from finenginepy.dcf_model import (
    calculate_wacc,
    get_wacc_breakdown,
    load_macro_assumptions,
    run_dcf_valuation,
)
from finenginepy.ddm_model import run_ddm_valuation
from finenginepy.guards import (
    ValuationError,
    sanitize_peer_list,
    sanitize_ticker,
    validate_company,
)
from finenginepy.monte_carlo import run_monte_carlo_simulation
from finenginepy.pipeline import generate_excel_workbook, generate_pdf_bytes
from finenginepy.sensitivity import build_ddm_sensitivity_matrix, build_sensitivity_matrix

# MUST BE THE FIRST STREAMLIT COMMAND
st.set_page_config(
    page_title="FinEngine | Valuation Platform",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Verify database HTTPS configuration
init_db()


# --- Core Data Caching Pipeline ---
@st.cache_data(ttl=3600, max_entries=100)
def load_and_cache_data(ticker: str) -> tuple[dict, pd.DataFrame]:
    fetched = fetch_raw_data(ticker)
    if fetched is None:
        raise ValueError(f"Could not fetch market data for {ticker}.")
    inc, bal, cf, info = fetched
    clean_data = clean_financials(inc, bal, cf, load_macro_assumptions()["default_tax_rate"])
    return info, clean_data


@st.cache_data(ttl=3600, max_entries=100)
def load_cached_comps(
    ticker: str,
    info: dict,
    custom_peers_tuple: tuple[str, ...]
) -> tuple[pd.DataFrame, dict]:
    peer_list = list(custom_peers_tuple) if custom_peers_tuple else None
    res = run_peer_comps(ticker, info, peer_list)
    if res is None:
        raise ValueError("Could not compute peer comparables.")
    return res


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


# --- Phase 3: Private Wealth Gold Glassmorphism & Typography ---
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif !important;
    }

    /* Warm Carbon Background with Ambient Champagne Glow */
    .stApp {
        background: radial-gradient(circle at 15% 10%, rgba(245, 158, 11, 0.06), transparent 38%),
                    radial-gradient(circle at 85% 20%, rgba(156, 163, 175, 0.04), transparent 42%),
                    #0C0C0E !important;
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}

    /* Frosted Graphite Sidebar */
    [data-testid="stSidebar"] {
        background: rgba(22, 22, 26, 0.85) !important;
        backdrop-filter: blur(16px) !important;
        -webkit-backdrop-filter: blur(16px) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.06) !important;
    }

    /* Graphite Glass Metric Cards with Champagne Amber Top Border */
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, rgba(22, 22, 26, 0.92) 0%, rgba(22, 22, 26, 0.65) 100%) !important;
        backdrop-filter: blur(14px) !important;
        -webkit-backdrop-filter: blur(14px) !important;
        border: 1px solid rgba(255, 255, 255, 0.07) !important;
        border-top: 1px solid rgba(245, 158, 11, 0.45) !important;
        padding: 18px 22px !important;
        border-radius: 12px !important;
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.55) !important;
        transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.25s ease, box-shadow 0.25s ease !important;
    }
    [data-testid="stMetric"]:hover {
        transform: translateY(-4px) !important;
        border-color: rgba(245, 158, 11, 0.65) !important;
        box-shadow: 0 12px 34px rgba(245, 158, 11, 0.12) !important;
    }

    /* Soft Silver Labels & Monospace Financial Numbers */
    [data-testid="stMetricLabel"], label {
        color: #9CA3AF !important;
        font-size: 0.74rem !important;
        text-transform: uppercase !important;
        letter-spacing: 0.6px !important;
        font-weight: 600 !important;
    }
    [data-testid="stMetricValue"] {
        font-family: 'JetBrains Mono', monospace !important;
        font-variant-numeric: tabular-nums !important;
        color: #F9FAFB !important;
        font-size: 1.55rem !important;
        font-weight: 700 !important;
        letter-spacing: -0.5px !important;
    }
    [data-testid="stMetricDelta"], [data-testid="stDataFrame"] {
        font-family: 'JetBrains Mono', monospace !important;
        font-variant-numeric: tabular-nums !important;
    }

    /* Graphite Bento-Grid Containers, Tables & Alerts */
    [data-testid="stDataFrame"], [data-testid="stAlert"], [data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(22, 22, 26, 0.72) !important;
        backdrop-filter: blur(12px) !important;
        border: 1px solid rgba(255, 255, 255, 0.07) !important;
        border-radius: 12px !important;
    }

    /* Champagne Amber Primary Action Button */
    button[kind="primary"] {
        background: linear-gradient(135deg, #F59E0B 0%, #D97706 100%) !important;
        color: #0C0C0E !important;
        font-weight: 700 !important;
        letter-spacing: 0.4px !important;
        border: none !important;
        border-radius: 8px !important;
        transition: all 0.25s cubic-bezier(0.22, 1, 0.36, 1) !important;
        box-shadow: 0 4px 14px rgba(245, 158, 11, 0.22) !important;
    }
    button[kind="primary"]:hover {
        box-shadow: 0 6px 22px rgba(245, 158, 11, 0.45) !important;
        transform: translateY(-2px) scale(1.01) !important;
    }

    /* Institutional Champagne Status Pill */
    .model-pill {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: rgba(245, 158, 11, 0.10);
        border: 1px solid rgba(245, 158, 11, 0.30);
        color: #F59E0B;
        padding: 6px 14px;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        letter-spacing: 0.8px;
        text-transform: uppercase;
        margin-bottom: 18px;
    }
    .status-dot {
        width: 7px;
        height: 7px;
        background-color: #F59E0B;
        border-radius: 50%;
        box-shadow: 0 0 8px #F59E0B;
    }
    </style>
""", unsafe_allow_html=True)

# Sleek Custom Header
st.markdown("""
    <h1 style="margin-bottom: 0px; font-weight: 700; letter-spacing: -0.5px;">
        FinEngine <span style="color: #F59E0B; font-weight: 400;">| Enterprise Valuation</span>
    </h1>
    <p style="color: #9CA3AF; font-size: 1.0rem; margin-top: 4px; margin-bottom: 24px;">
        Institutional-grade 3-Stage DCF and Dividend Discount Models with glass-box cash flow schedules.
    </p>
""", unsafe_allow_html=True)

require_auth()

if st.sidebar.radio("Valuation market", ["US", "India"], key="market_False") == "India":
    from finenginepy.india_terminal import render
    render(batch=False)
    st.stop()

# --- Session State Initialization ---
if "valuation_active" not in st.session_state:
    st.session_state["valuation_active"] = False

# --- Sidebar: Controls ---
st.sidebar.header("Model Controls")
raw_ticker_input = st.sidebar.text_input("Stock Ticker", value="AAPL").upper().strip()
use_live_tnx = st.sidebar.toggle("Use Live 10Y Treasury Yield (^TNX)", value=True)

st.sidebar.subheader("DCF Levers (Corporates)")
short_term_growth = st.sidebar.slider(
    "Stage 1: High Growth Rate (Y1-Y5)",
    min_value=-0.10,
    max_value=0.40,
    value=0.08,
    step=0.01
)
perpetual_growth = st.sidebar.slider(
    "Stage 3: Terminal Growth Rate",
    min_value=0.01,
    max_value=0.045,
    value=0.025,
    step=0.0025
)

st.sidebar.subheader("DDM Levers (Financials)")
div_growth_rate = st.sidebar.slider(
    "Dividend Growth Rate (Y1-Y5)",
    min_value=0.01,
    max_value=0.15,
    value=0.06,
    step=0.01
)

st.sidebar.subheader("Peer Comps Basket")
custom_peers_input = st.sidebar.text_input(
    "Custom Peers (comma-separated, max 8)",
    value="",
    placeholder="e.g. MSFT, GOOG, NVDA, META"
)

run_btn = st.sidebar.button("Run Intrinsic Valuation", type="primary", use_container_width=True)


with st.sidebar.expander("Submit Feedback / Report Bug"):
    st.caption("GitHub issues are public. Leave out credentials, account details and portfolio data.")
    try:
        # Only fixed, bounded values enter the URL. Users write their report on GitHub.
        report_type = st.radio("Report type", ("Feedback", "Bug report"), horizontal=True)
        template = (
            "Steps to reproduce\n\nExpected result\n\nActual result"
            if report_type == "Bug report" else "What would you like to improve and why?"
        )
        query = urlencode({"title": f"[{report_type}] Valuation Terminal — ", "body": template})
        st.link_button(
            "Draft on GitHub", f"https://github.com/yparv86-ctrl/FinEngine/issues/new?{query}",
            type="primary", use_container_width=True,
        )
    except Exception:
        st.markdown("[Open GitHub Issues](https://github.com/yparv86-ctrl/FinEngine/issues)")

if run_btn:
    st.session_state["valuation_active"] = True

if st.session_state["valuation_active"] and raw_ticker_input:
    try:
        # Strict Regex Input Sanitization (Blocks XSS, SQLi & DoS Peer Flooding)
        ticker_input = sanitize_ticker(raw_ticker_input)
        custom_peers = sanitize_peer_list(custom_peers_input, max_peers=8)

        with st.spinner(f"Ingesting ledgers and running valuation models for {ticker_input}..."):
            info, clean_data = load_and_cache_data(ticker_input)
            model_route = validate_company(info, clean_data)
            base_macro = load_macro_assumptions()
            macro = dict(base_macro) if isinstance(base_macro, dict) else {}

            base_rf = float(macro.get("risk_free_rate", 0.042))
            live_rf, is_live = fetch_live_treasury_yield(fallback_rate=base_rf)
            active_rf = live_rf if (use_live_tnx and is_live) else base_rf
            macro["risk_free_rate"] = active_rf
            rf_badge = f"Live ^TNX: {active_rf * 100:.2f}%" if (use_live_tnx and is_live) else f"Static Rf: {active_rf * 100:.2f}%"

            current_price = float(info.get('currentPrice') or info.get('regularMarketPrice') or 0.0)

            # HTML-escape external strings before rendering inside unsafe_allow_html
            company_name = html.escape(str(info.get("longName") or ticker_input))
            sector = html.escape(str(info.get("sector") or "Equity Asset"))
            exchange = html.escape(str(info.get("exchange") or "MKT"))

            projection_df = pd.DataFrame()
            ev_bridge: dict = {}
            wacc_details: dict = {}

            if model_route == "DDM":
                badge_text = f"Financial Institution • Dividend Discount Engine (DDM) • {rf_badge}"
                ddm_result = run_ddm_valuation(
                    info,
                    macro,
                    forecast_years=5,
                    dividend_growth_rate=div_growth_rate,
                    terminal_growth_rate=perpetual_growth
                )
                if ddm_result is None:
                    raise ValueError("DDM valuation did not return a valid result.")
                intrinsic_val, cost_of_capital = ddm_result
            else:
                badge_text = f"Standard Corporate • 3-Stage DCF Engine • {rf_badge}"
                wacc_details = get_wacc_breakdown(info, macro)
                wacc_result = calculate_wacc(info, macro)
                if wacc_result is None:
                    raise ValueError("WACC calculation did not return a valid result.")
                cost_of_capital, mkt_cap, debt = wacc_result

                dcf_res = run_dcf_valuation(
                    clean_data,
                    info,
                    macro,
                    cost_of_capital,
                    mkt_cap,
                    debt,
                    high_growth_rate=short_term_growth,
                    perpetual_growth_rate=perpetual_growth,
                    return_details=True,
                )
                if isinstance(dcf_res, tuple):
                    intrinsic_val, projection_df, ev_bridge = dcf_res
                    cost_of_capital = ev_bridge["effective_wacc"]
                    st.caption("DCF uses reconciled FCFF and a WACC floor of terminal growth plus 1 percentage point.")
                else:
                    intrinsic_val = float(dcf_res)

            st.markdown(f"""
                <div style="margin-bottom: 8px;">
                    <span style="font-size: 1.45rem; font-weight: 700; color: #F9FAFB;">{company_name}</span>
                    <span style="color: #9CA3AF; font-size: 0.92rem; margin-left: 10px;">{sector} &bull; {exchange}: {ticker_input}</span>
                </div>
                <div class="model-pill"><span class="status-dot"></span>Active Route: {badge_text}</div>
            """, unsafe_allow_html=True)

        # --- Top KPIs ---
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Market Price", f"${current_price:.2f}")
        col2.metric("Intrinsic Value", f"${intrinsic_val:.2f}")
        col3.metric("Discount Rate", f"{cost_of_capital * 100:.2f}%")

        spread = ((intrinsic_val - current_price) / current_price) * 100 if current_price else 0.0
        verdict = "UNDERVALUED" if intrinsic_val > current_price else "- OVERVALUED"
        col4.metric("Spread / Verdict", f"{spread:+.1f}%", delta=verdict)

        st.divider()

        # --- Glass-Box Institutional Transparency Drawer ---
        st.subheader("Glass-Box Valuation Architecture & Capital Breakdown")
        with st.container(border=True):
            if model_route == "DCF" and not projection_df.empty and ev_bridge:
                gb_tab1, gb_tab2, gb_tab3 = st.tabs([
                    "10-Year DCF Cash Flow Schedule",
                    "Enterprise-to-Equity Bridge",
                    "WACC & CAPM Decomposition",
                ])

                with gb_tab1:
                    st.caption(
                        f"Explicit 10-Year Free Cash Flow forecast (Stage 1: {short_term_growth*100:.1f}% high growth "
                        f"fading linearly in Stage 2 to {perpetual_growth*100:.2f}% terminal growth, discounted at {cost_of_capital*100:.2f}% WACC)"
                    )
                    st.dataframe(
                        projection_df.style.format({
                            "Growth Rate": "{:.2%}",
                            "Projected FCF ($B)": "${:,.2f}B",
                            "Discount Factor": "{:.3f}x",
                            "PV of FCF ($B)": "${:,.2f}B",
                        }),
                        use_container_width=True,
                        hide_index=True,
                    )

                with gb_tab2:
                    st.caption("Institutional reconciliation from Present Value of Operating Cash Flows to Implied Equity Share Price")
                    b_c1, b_c2, b_c3, b_c4 = st.columns(4)
                    b_c1.metric("PV of 10Y Explicit FCF", f"${ev_bridge['pv_10yr_fcf'] / 1e9:,.2f}B")
                    b_c2.metric(
                        "PV of Terminal Value",
                        f"${ev_bridge['pv_terminal_value'] / 1e9:,.2f}B",
                        delta=f"{ev_bridge['tv_pct_of_ev']:.1f}% of EV",
                        delta_color="off",
                    )
                    b_c3.metric("Implied Enterprise Value", f"${ev_bridge['enterprise_value'] / 1e9:,.2f}B")
                    b_c4.metric(
                        "Net Debt Adjustments",
                        f"${(ev_bridge['plus_cash'] - ev_bridge['less_debt']) / 1e9:+,.2f}B",
                        delta=f"Cash ${ev_bridge['plus_cash']/1e9:.1f}B | Debt ${ev_bridge['less_debt']/1e9:.1f}B",
                        delta_color="off",
                    )

                    bridge_table = pd.DataFrame([
                        {"Bridge Component": "1. Cumulative Present Value of 10-Year Explicit FCF", "Value": f"${ev_bridge['pv_10yr_fcf'] / 1e9:,.2f}B"},
                        {"Bridge Component": "2. Present Value of Terminal Value (Gordon Growth Model)", "Value": f"${ev_bridge['pv_terminal_value'] / 1e9:,.2f}B"},
                        {"Bridge Component": "3. Implied Enterprise Value (1 + 2)", "Value": f"${ev_bridge['enterprise_value'] / 1e9:,.2f}B"},
                        {"Bridge Component": "4. (+) Cash & Marketable Securities", "Value": f"+${ev_bridge['plus_cash'] / 1e9:,.2f}B"},
                        {"Bridge Component": "5. (-) Total Short & Long-Term Debt", "Value": f"-${ev_bridge['less_debt'] / 1e9:,.2f}B"},
                        {"Bridge Component": "6. Implied Total Equity Value (3 + 4 - 5)", "Value": f"${ev_bridge['equity_value'] / 1e9:,.2f}B"},
                        {"Bridge Component": "7. (÷) Diluted Shares Outstanding", "Value": f"{ev_bridge['shares_outstanding'] / 1e9:,.3f}B Shares"},
                        {"Bridge Component": "8. Implied Intrinsic Value Per Share", "Value": f"${ev_bridge['intrinsic_value_per_share']:,.2f}"},
                    ])
                    st.dataframe(bridge_table, use_container_width=True, hide_index=True)

                with gb_tab3:
                    st.caption("Weighted Average Cost of Capital (WACC) and CAPM Cost of Equity derivation")
                    w_c1, w_c2, w_c3, w_c4 = st.columns(4)
                    w_c1.metric("CAPM Cost of Equity (Ke)", f"{wacc_details['cost_of_equity'] * 100:.2f}%")
                    w_c2.metric("After-Tax Cost of Debt (Kd)", f"{wacc_details['after_tax_cost_of_debt'] * 100:.2f}%")
                    w_c3.metric("Capital Weights (E / D)", f"{wacc_details['weight_equity']*100:.1f}% / {wacc_details['weight_debt']*100:.1f}%")
                    w_c4.metric("Equity Beta (β)", f"{wacc_details['beta']:.2f}")

                    wacc_df = pd.DataFrame([
                        {"Parameter": "Risk-Free Rate (10Y US Treasury Benchmark)", "Value": f"{wacc_details['risk_free_rate'] * 100:.2f}%"},
                        {"Parameter": "Levered Equity Beta (β)", "Value": f"{wacc_details['beta']:.2f}"},
                        {"Parameter": "Equity Risk Premium (ERP)", "Value": f"{wacc_details['equity_risk_premium'] * 100:.2f}%"},
                        {"Parameter": "CAPM Cost of Equity (Ke = Rf + β × ERP)", "Value": f"{wacc_details['cost_of_equity'] * 100:.2f}%"},
                        {"Parameter": "Estimated Pre-Tax Cost of Debt", "Value": f"{wacc_details['pre_tax_cost_of_debt'] * 100:.2f}%"},
                        {"Parameter": "Effective Corporate Tax Rate", "Value": f"{wacc_details['tax_rate'] * 100:.1f}%"},
                        {"Parameter": "After-Tax Cost of Debt (Kd)", "Value": f"{wacc_details['after_tax_cost_of_debt'] * 100:.2f}%"},
                        {"Parameter": "Equity Market Cap Weight (We)", "Value": f"{wacc_details['weight_equity'] * 100:.2f}%"},
                        {"Parameter": "Total Debt Weight (Wd)", "Value": f"{wacc_details['weight_debt'] * 100:.2f}%"},
                        {"Parameter": "Blended WACC ((We × Ke) + (Wd × Kd))", "Value": f"{wacc_details['wacc'] * 100:.2f}%"},
                    ])
                    st.dataframe(wacc_df, use_container_width=True, hide_index=True)
            else:
                st.caption("CAPM Cost of Equity & Dividend Discount Model Parameters")
                d_c1, d_c2, d_c3, d_c4 = st.columns(4)
                d_c1.metric("Risk-Free Rate (Rf)", f"{active_rf * 100:.2f}%")
                d_c2.metric("Equity Beta (β)", f"{info.get('beta', 1.0):.2f}")
                d_c3.metric("Cost of Equity (Ke)", f"{cost_of_capital * 100:.2f}%")
                d_c4.metric("Stage 1 Div. Growth", f"{div_growth_rate * 100:.1f}%")

        st.divider()

        # --- Middle Row: Visuals & Sensitivity ---
        mid_col1, mid_col2 = st.columns([1, 1])

        with mid_col1:
            with st.container(border=True):
                st.subheader("Historical Cash Performance")
                plot_df = clean_data.dropna(subset=['Revenue', 'Free Cash Flow'])
                dates = [str(d).split(' ')[0] for d in plot_df.index]

                # --- Background Matplotlib Chart (Rendered In-Memory for PDF Export) ---
                fig, ax = plt.subplots(figsize=(6, 3.2))
                try:
                    x = range(len(dates))
                    w = 0.35
                    ax.bar([i - w / 2 for i in x], plot_df['Revenue'] / 1e9, w, label="Revenue", color="#4B5563")
                    ax.bar([i + w / 2 for i in x], plot_df['Free Cash Flow'] / 1e9, w, label="Free Cash Flow", color="#F59E0B")
                    ax.set_ylabel("Billions (USD)")
                    ax.set_xticks(list(x))
                    ax.set_xticklabels(dates)
                    ax.legend()
                    chart_buf = BytesIO()
                    fig.savefig(chart_buf, format="png", dpi=200, bbox_inches="tight")
                    chart_buf.seek(0)
                finally:
                    plt.close(fig)

                # --- Interactive Plotly Chart (For Web UI) ---
                fig_plotly = go.Figure()
                fig_plotly.add_trace(go.Bar(
                    x=dates,
                    y=plot_df['Revenue'] / 1e9,
                    name='Revenue',
                    marker_color='#4B5563'
                ))
                fig_plotly.add_trace(go.Bar(
                    x=dates,
                    y=plot_df['Free Cash Flow'] / 1e9,
                    name='Free Cash Flow',
                    marker_color='#F59E0B'
                ))

                fig_plotly.update_layout(
                    barmode='group',
                    paper_bgcolor='rgba(0,0,0,0)',
                    plot_bgcolor='rgba(0,0,0,0)',
                    font=dict(color='#9CA3AF', family='Inter'),
                    margin=dict(l=0, r=0, t=10, b=0),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                    yaxis_title="Billions (USD)"
                )
                st.plotly_chart(fig_plotly, use_container_width=True)

                # --- Multi-Ratio Health Trends ---
                st.subheader("Operating Efficiency & Capital Ratios")
                ratio_tab1, ratio_tab2, ratio_tab3 = st.tabs(["FCF Margin", "Net Margin", "ROIC"])

                with ratio_tab1:
                    fcf_margin = pd.DataFrame({
                        'Date': dates,
                        'FCF Margin (%)': (plot_df['Free Cash Flow'] / plot_df['Revenue']) * 100
                    }).set_index('Date')
                    st.line_chart(fcf_margin, color="#F59E0B", height=190)

                with ratio_tab2:
                    net_margin = pd.DataFrame({
                        'Date': dates,
                        'Net Profit Margin (%)': (plot_df['Net Income'] / plot_df['Revenue']) * 100
                    }).set_index('Date')
                    st.line_chart(net_margin, color="#10B981", height=190)

                with ratio_tab3:
                    if 'Invested Capital' in plot_df.columns and plot_df['Invested Capital'].isna().sum() == 0:
                        tax_rate = macro.get("default_tax_rate", 0.21) if isinstance(macro, dict) else 0.21
                        nopat = plot_df['Operating Income'] * (1 - tax_rate)
                        roic_series = (nopat / plot_df['Invested Capital']) * 100
                        roic_df = pd.DataFrame({'Date': dates, 'ROIC (%)': roic_series}).set_index('Date')
                        st.line_chart(roic_df, color="#9CA3AF", height=190)
                    else:
                        st.caption("Invested capital structure not applicable or missing for this ticker.")

        active_matrix = pd.DataFrame()

        with mid_col2:
            with st.container(border=True):
                if model_route == "DCF":
                    st.subheader("Valuation Multiverse (Sensitivity)")
                    st.caption("Intrinsic value per share across WACC and terminal growth scenarios")
                    active_matrix = build_sensitivity_matrix(
                        clean_data,
                        info,
                        cost_of_capital,
                        base_g=perpetual_growth,
                        short_term_growth=short_term_growth
                    )
                    st.dataframe(
                        active_matrix.style.highlight_max(axis=None, color='#F59E0B33').format("${:.2f}", na_rep="N/A"),
                        use_container_width=True
                    )
                else:
                    st.subheader("Dividend Policy Analysis")
                    base_div = info.get('dividendRate') or info.get('trailingAnnualDividendRate', 0)
                    payout = (info.get('payoutRatio') or 0) * 100
                    c_div1, c_div2 = st.columns(2)
                    c_div1.metric("Base Dividend (DPS)", f"${base_div:.2f}")
                    c_div2.metric("Payout Ratio", f"{payout:.1f}%")

                    st.subheader("DDM Valuation Multiverse")
                    st.caption("Intrinsic value per share across Cost of Equity and dividend growth scenarios")
                    active_matrix = build_ddm_sensitivity_matrix(
                        info,
                        cost_of_capital,
                        div_growth_rate=div_growth_rate,
                        base_terminal_g=perpetual_growth
                    )
                    if not active_matrix.empty:
                        st.dataframe(
                            active_matrix.style.highlight_max(axis=None, color='#F59E0B33').format("${:.2f}", na_rep="N/A"),
                            use_container_width=True
                        )
                    else:
                        st.caption("Unable to compute sensitivity matrix: Missing or non-positive dividend baseline.")

        st.divider()

        # --- Phase 5C: Monte Carlo Valuation Distribution (1,000 Trials) ---
        st.subheader("Monte Carlo Valuation Distribution (1,000 Stochastic Trials)")
        active_stage1_g = div_growth_rate if model_route == "DDM" else short_term_growth
        mc_res = run_monte_carlo_simulation(
            base_intrinsic_val=float(intrinsic_val),
            base_discount_rate=float(cost_of_capital),
            base_stage1_growth=float(active_stage1_g),
            base_terminal_growth=float(perpetual_growth),
            current_price=float(current_price),
            n_simulations=1000,
            dividend_per_share=base_div if model_route == "DDM" else None,
            base_fcf=float(ev_bridge.get("base_fcf", 0.0)) if ev_bridge else None,
            total_cash=float(ev_bridge.get("plus_cash", 0.0)) if ev_bridge else 0.0,
            total_debt=float(ev_bridge.get("less_debt", 0.0)) if ev_bridge else 0.0,
            shares_outstanding=float(ev_bridge.get("shares_outstanding", 0.0)) if ev_bridge else None,
        )

        st.caption("Trial terminal growth is bounded between 0.5% and 4.5%. DDM excludes trials where cost of equity is at or below perpetual growth.")
        mc_col1, mc_col2 = st.columns([1.35, 1])

        with mc_col1:
            with st.container(border=True):
                st.caption("Simulated Intrinsic Value Probability Density ($ / Share)")
                fig_mc = go.Figure()
                fig_mc.add_trace(go.Histogram(
                    x=mc_res["simulated_values"],
                    nbinsx=38,
                    name="Simulated Fair Value",
                    marker_color="#F59E0B",
                    opacity=0.82,
                ))
                fig_mc.add_vline(
                    x=current_price,
                    line_dash="dash",
                    line_color="#EF4444",
                    annotation_text=f"Market (${current_price:.2f})",
                    annotation_position="top left",
                )
                fig_mc.add_vline(
                    x=mc_res["p50_median"],
                    line_dash="solid",
                    line_color="#10B981",
                    annotation_text=f"Median (${mc_res['p50_median']:.2f})",
                    annotation_position="top right",
                )
                fig_mc.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#9CA3AF", family="Inter"),
                    margin=dict(l=0, r=0, t=24, b=0),
                    xaxis_title="Simulated Intrinsic Share Price ($)",
                    yaxis_title="Trial Frequency",
                    height=290,
                    showlegend=False,
                )
                st.plotly_chart(fig_mc, use_container_width=True)

        with mc_col2:
            with st.container(border=True):
                st.caption("Stochastic Percentile Benchmarks & Upside Probability")
                mc_k1, mc_k2 = st.columns(2)
                mc_k1.metric("Bear Case (P10)", f"${mc_res['p10_bear']:.2f}")
                mc_k2.metric("Base Median (P50)", f"${mc_res['p50_median']:.2f}")

                mc_k3, mc_k4 = st.columns(2)
                mc_k3.metric("Bull Case (P90)", f"${mc_res['p90_bull']:.2f}")
                prob_uv = mc_res["prob_undervalued"]
                prob_label = "HIGH CONVICTION" if prob_uv >= 50 else "- LOW CONVICTION"
                mc_k4.metric("Upside Prob.", f"{prob_uv:.1f}%", delta=prob_label)

        st.divider()

        # --- Peer Comparables (Relative Valuation) Engine ---
        st.subheader("Peer Comparables & Relative Valuation")
        with st.spinner("Benchmarking trading multiples against sector peers..."):
            comps_df, comps_summary = load_cached_comps(ticker_input, info, custom_peers)

        comp_col1, comp_col2 = st.columns([1.3, 1])

        with comp_col1:
            with st.container(border=True):
                st.caption("Trading Multiples Benchmark (Target vs. Sector Peers & Median)")
                display_comps_cols = ["Ticker", "Price", "Trailing P/E", "Forward P/E", "EV/EBITDA", "P/FCF"]
                st.dataframe(
                    comps_df[display_comps_cols].style.format({
                        "Price": "${:.2f}",
                        "Trailing P/E": "{:.1f}x",
                        "Forward P/E": "{:.1f}x",
                        "EV/EBITDA": "{:.1f}x",
                        "P/FCF": "{:.1f}x",
                    }, na_rep="—"),
                    use_container_width=True,
                    hide_index=True
                )

                implied_rel = comps_summary["implied_relative_price"]
                rel_spread = comps_summary["relative_spread_pct"]
                m_c1, m_c2 = st.columns(2)
                if not pd.isna(implied_rel):
                    rel_verdict = "DISCOUNT TO PEERS" if rel_spread > 0 else "- PREMIUM TO PEERS"
                    m_c1.metric("Implied Relative Value", f"${implied_rel:.2f}")
                    m_c2.metric("Relative Spread", f"{rel_spread:+.1f}%", delta=rel_verdict)
                else:
                    st.caption("Insufficient positive peer multiples to compute blended relative value.")

        with comp_col2:
            with st.container(border=True):
                st.caption("Target vs. Peer Median Multiples")
                mult_names = ["Trailing P/E", "Forward P/E", "EV/EBITDA", "P/FCF"]
                target_vals = [comps_summary["target_multiples"].get(m, 0) or 0 for m in mult_names]
                median_vals = [comps_summary["medians"].get(m, 0) or 0 for m in mult_names]

                fig_comps = go.Figure()
                fig_comps.add_trace(go.Bar(
                    x=mult_names,
                    y=target_vals,
                    name=ticker_input,
                    marker_color="#F59E0B"
                ))
                fig_comps.add_trace(go.Bar(
                    x=mult_names,
                    y=median_vals,
                    name="Peer Median",
                    marker_color="#4B5563"
                ))
                fig_comps.update_layout(
                    barmode="group",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    font=dict(color="#9CA3AF", family="Inter"),
                    margin=dict(l=0, r=0, t=10, b=0),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                    yaxis_title="Multiple (x)",
                    height=310
                )
                st.plotly_chart(fig_comps, use_container_width=True)

        st.divider()

        # --- Bottom Section: Institutional Deliverables (100% In-Memory PDF & Excel) ---
        st.subheader("Institutional Deliverables")

        pdf_bytes = generate_pdf_bytes(
            ticker=ticker_input,
            current_price=current_price,
            intrinsic_val=intrinsic_val,
            cost_of_capital=cost_of_capital,
            chart_buffer=chart_buf,
        )

        excel_bytes = generate_excel_workbook(
            ticker=ticker_input,
            model_route=model_route,
            current_price=current_price,
            intrinsic_val=intrinsic_val,
            cost_of_capital=cost_of_capital,
            sensitivity_df=active_matrix,
            comps_df=comps_df,
            clean_data=clean_data,
        )

        dl_col1, dl_col2 = st.columns(2)
        with dl_col1:
            st.download_button(
                label=f"Download {ticker_input} Executive PDF Tear-Sheet",
                data=pdf_bytes,
                file_name=f"{ticker_input}_Valuation_Report.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
        with dl_col2:
            st.download_button(
                label=f"Download {ticker_input} 4-Tab Excel Model (.xlsx)",
                data=excel_bytes,
                file_name=f"{ticker_input}_FinEngine_Model.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        if run_btn:
            log_valuation(ticker_input, model_route, current_price, intrinsic_val, cost_of_capital)

    except ValuationError as ve:
        st.error(str(ve))
    except Exception:
        st.error(
            "Execution Error: Unable to complete valuation for the requested parameters. "
            "Please verify the ticker symbol and network connection."
        )

st.caption(
    "FinEngine is provided for informational and educational research only "
    "and does not constitute investment advice."
)
