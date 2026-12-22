from io import BytesIO

import yfinance as yf
import pandas as pd
import streamlit as st

from finenginepy.dcf_model import run_dcf_valuation
from finenginepy.guards import ValuationError, sanitize_ticker
from finenginepy.market_symbols import indian_provider_symbol, verified_indian_listing
from finenginepy.scenarios import implied_fcff_growth, residual_income

@st.cache_data(ttl=3600, max_entries=100)
def provider_snapshot(identifier):
    stock = yf.Ticker(identifier)
    metadata = stock.info
    annual = stock.financials
    revenues = annual.loc["Total Revenue"].dropna() if "Total Revenue" in annual.index else pd.Series(dtype=float)
    return {key: metadata.get(key) for key in ("symbol", "exchange", "currency", "financialCurrency")}, revenues


def render_research(*, allow_provider: bool):
    st.title("Research scenarios")
    st.caption("Illustrative inputs. Enter your own statement figures and assumptions. No live quotes are fetched.")
    market = st.selectbox("Listing market", ["US", "NSE", "BSE"])
    currency = "USD" if market == "US" else "INR"
    units = "millions" if market == "US" else "crore"
    raw = st.text_input("Listing symbol or BSE security code", key=f"scenario_symbol_{market}")
    if raw:
        try:
            symbol = sanitize_ticker(raw) if market == "US" else indian_provider_symbol(raw, market)
            st.caption(f"Provider identifier: {symbol} · Quote and statement inputs must both use {currency}.")
        except ValuationError as exc:
            st.warning(str(exc))
            st.stop()
    if allow_provider and market in ("NSE", "BSE") and raw and st.button("Check listing and annual revenue"):
        try:
            metadata, revenues = provider_snapshot(symbol)
            verified_indian_listing(raw, market, metadata)
        except ValuationError as exc:
            st.warning(str(exc))
        except Exception:
            st.warning("The data provider could not complete the coverage check.")
        else:
            st.success(f"{symbol}: listing, quote currency and statement currency confirmed.")
            if revenues.empty:
                st.warning("Annual revenue unavailable from the provider.")
            else:
                st.dataframe((revenues.sort_index() / 1e7).rename("Annual revenue (INR crore)"))
    model = st.radio("Model", ["Residual income", "Reverse DCF", "Three-stage DCF"], horizontal=True)
    with st.form(f"scenario_{market}_{model}"):
        if model != "Three-stage DCF":
            years = st.number_input("Explicit forecast years", 1, 30, 5)
        if model == "Residual income":
            st.caption("Assumes clean-surplus accounting, constant return on equity and payout, and zero residual income after the forecast.")
            book = st.number_input(f"Opening common book value per share ({currency})", value=100.0)
            roe = st.number_input("Return on equity (%)", 0.0, 100.0, 12.0)
            payout = st.number_input("Dividend payout (%)", 0.0, 100.0, 50.0)
            rate = st.number_input("Cost of equity (%)", 0.1, 100.0, 10.0)
        else:
            if model == "Reverse DCF":
                st.caption("Solves for constant annual FCFF growth during the forecast. Use nominal WACC and terminal growth in the same currency.")
            if model == "Reverse DCF":
                price = st.number_input(f"Observed price per share ({currency})", value=100.0)
            else:
                st.caption("Five years of explicit growth followed by five years of fade. Enter reconciled FCFF and nominal rates for this currency.")
                high = st.number_input("Initial FCFF growth (%)", -90.0, 100.0, 5.0)
            shares = st.number_input(f"Shares outstanding ({units} of shares)", value=10.0)
            fcff = st.number_input(f"Base FCFF ({currency} {units})", value=100.0)
            debt = st.number_input(f"Debt ({currency} {units})", value=0.0)
            cash = st.number_input(f"Cash ({currency} {units})", value=0.0)
            rate = st.number_input("WACC (%)", 0.1, 100.0, 10.0)
            terminal = st.number_input("Perpetual growth (%)", -10.0, 30.0, 2.0)
        run = st.form_submit_button("Calculate scenario")
    # A download can trigger a Streamlit rerun. Restore only this exact DCF case.
    if model == "Three-stage DCF":
        case = (market, raw, fcff, shares, cash, debt, rate, high, terminal)
        if run:
            st.session_state["last_dcf_case"] = case
        run = st.session_state.get("last_dcf_case") == case
    else:
        st.session_state.pop("last_dcf_case", None)
    if run:
        try:
            if model == "Residual income":
                value, rows = residual_income(book, roe / 100, payout / 100, rate / 100, years)
                st.metric("Equity value per share", f"{currency} {value:,.2f}")
                st.caption(f"All monetary columns in {currency} per share.")
                st.dataframe(pd.DataFrame(rows, columns=["Year", "Opening book", "Earnings", "Residual income", "Present value", "Closing book"]))
            elif model == "Reverse DCF":
                growth = implied_fcff_growth(price, fcff, debt, cash, shares, rate / 100, terminal / 100, years)
                st.metric("Implied annual FCFF growth", f"{growth:.2%}")
            else:
                if rate < terminal + 1:
                    raise ValuationError("Enter a WACC at least one percentage point above perpetual growth.")
                scale = 1e7 if currency == "INR" else 1e6
                value, projected, bridge = run_dcf_valuation(
                    pd.DataFrame({"FCFF": [fcff * scale]}),
                    {"totalCash": cash * scale, "sharesOutstanding": shares * scale},
                    {}, rate / 100, 0, debt * scale, high / 100, terminal / 100, True,
                )
                st.metric("Last calculated equity value per share", f"{currency} {value:,.2f}")
                st.caption(f"Calculated with base FCFF {fcff:g} {currency} {units}, WACC {rate:g}%, "
                           f"initial growth {high:g}% and perpetual growth {terminal:g}%. "
                           "Select Calculate scenario after editing inputs to update this result and workbook.")
                flows = {}
                for column, label in [("Projected FCF ($B)", "Projected FCFF"), ("PV of FCF ($B)", "PV of FCFF")]:
                    flows[f"{label} ({currency} {units})"] = projected.pop(column) * (1e9 / scale)
                schedule = projected.assign(**flows)
                st.dataframe(schedule)
                amounts = {name: bridge[key] / scale for name, key in (
                    ("PV of forecast FCFF", "pv_10yr_fcf"), ("PV of terminal value", "pv_terminal_value"),
                    ("Enterprise value", "enterprise_value"), ("Cash", "plus_cash"),
                    ("Debt", "less_debt"), ("Equity value", "equity_value"))}
                amounts_table = pd.Series(amounts, name=f"{currency} {units}").to_frame()
                st.dataframe(amounts_table)
                output = BytesIO()
                with pd.ExcelWriter(output, engine="openpyxl") as writer:
                    pd.Series({"Market": market, "Currency": currency, "Amount units": units,
                               "Shares in stated units": shares, "Base FCFF in stated units": fcff,
                               "Initial growth (%)": high, "Effective WACC (%)": rate,
                               "Perpetual growth (%)": terminal, "Value per share": value},
                              name="Value").to_excel(writer, sheet_name="Assumptions")
                    schedule.to_excel(writer, sheet_name="Projection", index=False)
                    amounts_table.to_excel(writer, sheet_name="Equity bridge")
                st.download_button("Download scenario workbook", output.getvalue(),
                                   file_name="FinEngine_DCF_scenario.xlsx", on_click="ignore")
        except ValuationError as exc:
            st.warning(str(exc))
