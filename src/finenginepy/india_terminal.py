"""INR DCF workflow for issuers with available filing controls."""
from io import BytesIO
from math import isfinite

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import yfinance as yf

from .data_fetcher import clean_financials
from .db import log_valuation
from .dcf_model import run_dcf_valuation
from .guards import ValuationError, validate_company
from .india_filings import FILING, reconcile_revenue
from .market_symbols import indian_provider_symbol, verified_indian_listing
from .pipeline import generate_excel_workbook, generate_pdf_bytes


@st.cache_data(ttl=1800, max_entries=100)
def _fetch(symbol):
    stock = yf.Ticker(symbol)
    return stock.info, stock.financials, stock.balance_sheet, stock.cashflow


def evaluate(raw, exchange, rate, tax, growth, terminal):
    if rate <= 0 or rate < terminal + 0.01 - 1e-12:
        raise ValuationError("Enter nominal INR WACC at least one percentage point above terminal growth.")
    symbol = indian_provider_symbol(raw, exchange)
    info, income, balance, cashflow = _fetch(symbol)
    verified_indian_listing(raw, exchange, info)
    reconcile_revenue(symbol, income)
    clean = clean_financials(income, balance, cashflow, tax)
    if validate_company(info, clean) != "DCF":
        raise ValuationError("This filing workflow supports corporate DCF.")
    price = float(info.get("currentPrice") or info.get("regularMarketPrice") or 0)
    if not isfinite(price) or price <= 0:
        raise ValuationError("A positive INR quote is required.")
    value = run_dcf_valuation(clean, info, {}, rate, info.get("marketCap"), info.get("totalDebt"), growth, terminal)
    if not isfinite(value):
        raise ValuationError("The calculated equity value is unavailable.")
    return symbol, clean, price, value


def render(batch=False):
    st.header("Indian equity DCF")
    st.caption("Coverage: Reliance Industries. NSE RELIANCE or BSE 500325. Quote and statements must both report INR. Source control: consolidated revenue for FY24 and FY25.")
    st.link_button("Audited consolidated statements", FILING)
    exchange = st.selectbox("Exchange", ["NSE", "BSE"])
    raw = st.text_input("Listing identifiers, separated by commas" if batch else "Listing identifier",
                        value="RELIANCE" if exchange == "NSE" else "500325", key=f"india_symbol_{batch}_{exchange}")
    rate = st.number_input("Nominal INR WACC (%)", min_value=0.01, max_value=100.0, value=None)
    tax = st.number_input("Normalized operating tax rate (%)", min_value=0., max_value=100., value=None)
    growth = st.number_input("Initial FCFF growth (%)", min_value=-90., max_value=100., value=None)
    term = st.number_input("Nominal perpetual growth (%)", min_value=-50., max_value=50., value=None)
    identity = (getattr(st.session_state.get("user"), "id", None), exchange, raw, rate, tax, growth, term)
    key = f"india_result_{batch}"
    if st.button("Run INR batch" if batch else "Run INR valuation"):
        st.session_state.pop(key, None)
        if None in (rate, tax, growth, term):
            st.warning("Supply all four INR assumptions.")
            return
        tokens = list(dict.fromkeys(t.strip().upper() for t in raw.split(",") if t.strip()))
        if not 1 <= len(tokens) <= (15 if batch else 1):
            st.warning("Check the number of listing identifiers.")
            return
        rows, skipped = [], []
        for token in tokens:
            try:
                rows.append(evaluate(token, exchange, rate/100, tax/100, growth/100, term/100))
            except ValuationError as exc:
                skipped.append((token, str(exc)))
            except Exception:
                skipped.append((token, "Unable to obtain complete provider data."))
        st.session_state[key] = identity, rows, skipped
    saved = st.session_state.get(key)
    if not saved or saved[0] != identity:
        return
    _, rows, skipped = saved
    for token, message in skipped:
        st.warning(f"{token}: {message}")
    if not rows:
        return
    table = pd.DataFrame([{"Ticker": symbol, "Currency": "INR", "Price (INR/share)": price,
                           "Intrinsic value (INR/share)": value, "Spread (%)": 100*(value/price-1)}
                          for symbol, _, price, value in rows]).sort_values("Spread (%)", ascending=False)
    st.dataframe(table, hide_index=True)
    if batch:
        out = BytesIO()
        table.to_excel(out, index=False, engine="openpyxl", sheet_name="INR batch")
        st.download_button("Download INR batch workbook", out.getvalue(), "INR_batch.xlsx")
        return
    symbol, clean, price, value = rows[0]
    st.caption("Statement source verified for the two revenue controls. FCFF uses provider components and the entered tax rate.")
    workbook = generate_excel_workbook(symbol, "DCF", price, value, rate/100, pd.DataFrame(), pd.DataFrame(), clean, currency="INR")
    st.download_button("Download valuation workbook", workbook, f"{symbol}_valuation.xlsx")
    fig, ax = plt.subplots()
    try:
        (clean[["Revenue", "Free Cash Flow"]]/1e7).plot(ax=ax)
        ax.set_ylabel("INR crore")
        image = BytesIO()
        fig.savefig(image, format="png", bbox_inches="tight")
    finally:
        plt.close(fig)
    pdf = generate_pdf_bytes(symbol, price, value, rate/100, image, currency="INR")
    st.download_button("Download valuation PDF", pdf, f"{symbol}_valuation.pdf")
    if st.button("Save INR valuation to my ledger"):
        try:
            log_valuation(symbol, "INR_DCF", price, value, rate/100)
        except Exception:
            st.error("Ledger save could not be confirmed. Check your ledger before retrying.")
        else:
            st.success("Valuation saved.")
