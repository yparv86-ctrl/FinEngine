from math import isfinite

from finenginepy.guards import ValuationError
import pandas as pd
import yaml


def load_macro_assumptions() -> dict:
    with open("config.yaml", "r") as file:
        return yaml.safe_load(file)["macro"]


def get_wacc_breakdown(info: dict, macro: dict) -> dict:
    """
    Computes WACC and returns a transparent institutional breakdown of all
    CAPM Cost of Equity, Cost of Debt, and Capital Structure components.
    """
    market_cap = float(info.get("marketCap") or 0.0)
    if info.get("totalDebt") is None or not isfinite(market_cap) or market_cap <= 0:
        raise ValuationError("Market capitalization and reported debt are required for WACC.")
    total_debt = float(info["totalDebt"])
    if not isfinite(total_debt) or total_debt < 0:
        raise ValuationError("Invalid reported debt.")

    total_capital = market_cap + total_debt
    weight_equity = market_cap / total_capital if total_capital > 0 else 1.0
    weight_debt = total_debt / total_capital if total_capital > 0 else 0.0

    raw_beta = info.get("beta")
    beta = float(raw_beta) if raw_beta is not None and 0.1 < float(raw_beta) < 4.0 else 1.0

    risk_free_rate = float(macro.get("risk_free_rate", 0.042))
    erp = float(macro.get("equity_risk_premium", 0.05))
    tax_rate = float(macro.get("default_tax_rate", 0.21))

    cost_of_equity = risk_free_rate + (beta * erp)

    pre_tax_cost_of_debt = max(risk_free_rate + 0.0085, 0.045)
    after_tax_cost_of_debt = pre_tax_cost_of_debt * (1.0 - tax_rate)

    wacc = (weight_equity * cost_of_equity) + (weight_debt * after_tax_cost_of_debt)

    return {
        "wacc": float(wacc),
        "market_cap": market_cap,
        "total_debt": total_debt,
        "total_capital": total_capital,
        "weight_equity": float(weight_equity),
        "weight_debt": float(weight_debt),
        "risk_free_rate": risk_free_rate,
        "beta": beta,
        "equity_risk_premium": erp,
        "cost_of_equity": float(cost_of_equity),
        "pre_tax_cost_of_debt": float(pre_tax_cost_of_debt),
        "tax_rate": tax_rate,
        "after_tax_cost_of_debt": float(after_tax_cost_of_debt),
    }


def calculate_wacc(info: dict, macro: dict) -> tuple[float, float, float]:
    """Backward-compatible wrapper returning (wacc, market_cap, total_debt)."""
    details = get_wacc_breakdown(info, macro)
    return details["wacc"], details["market_cap"], details["total_debt"]


def run_dcf_valuation(
    clean_data: pd.DataFrame,
    info: dict,
    macro: dict,
    wacc: float,
    market_cap: float,
    total_debt: float,
    high_growth_rate: float = 0.08,
    perpetual_growth_rate: float = 0.025,
    return_details: bool = False,
):
    """
    Executes a 3-Stage Discounted Cash Flow (DCF) valuation.
    If return_details=True, returns (intrinsic_value_per_share, projection_df, ev_bridge).
    """
    high_growth_years = 5
    transition_years = 5
    total_forecast_years = high_growth_years + transition_years

    safe_wacc = max(float(wacc), float(perpetual_growth_rate) + 0.01)

    if clean_data.empty or "FCFF" not in clean_data:
        raise ValuationError("Missing reconciled FCFF.")
    latest_fcf = float(clean_data["FCFF"].iloc[-1])
    shares_outstanding = float(info.get("sharesOutstanding") or 0)
    if not isfinite(latest_fcf) or latest_fcf <= 0:
        raise ValuationError("Latest FCFF must be finite and positive.")
    if not isfinite(shares_outstanding) or shares_outstanding <= 0:
        raise ValuationError("Positive finite shares outstanding required.")

    schedule_rows = []
    projected_fcf = []
    current_fcf = latest_fcf
    pv_of_fcf = 0.0

    # STAGE 1: High Growth Period (Years 1-5)
    for year in range(1, high_growth_years + 1):
        current_fcf = current_fcf * (1.0 + high_growth_rate)
        projected_fcf.append(current_fcf)
        discount_factor = (1.0 + safe_wacc) ** year
        pv_fcf = current_fcf / discount_factor
        pv_of_fcf += pv_fcf

        schedule_rows.append({
            "Year": f"Year {year}",
            "Stage": "Stage 1: High Growth",
            "Growth Rate": float(high_growth_rate),
            "Projected FCF ($B)": current_fcf / 1e9,
            "Discount Factor": float(discount_factor),
            "PV of FCF ($B)": pv_fcf / 1e9,
        })

    # STAGE 2: Transition Period (Years 6-10)
    decay_step = (high_growth_rate - perpetual_growth_rate) / transition_years
    current_growth_rate = high_growth_rate

    for step in range(1, transition_years + 1):
        year = high_growth_years + step
        current_growth_rate -= decay_step
        current_fcf = current_fcf * (1.0 + current_growth_rate)
        projected_fcf.append(current_fcf)
        discount_factor = (1.0 + safe_wacc) ** year
        pv_fcf = current_fcf / discount_factor
        pv_of_fcf += pv_fcf

        schedule_rows.append({
            "Year": f"Year {year}",
            "Stage": "Stage 2: Transition Fade",
            "Growth Rate": float(current_growth_rate),
            "Projected FCF ($B)": current_fcf / 1e9,
            "Discount Factor": float(discount_factor),
            "PV of FCF ($B)": pv_fcf / 1e9,
        })

    # STAGE 3: Terminal Value at Year 10
    terminal_fcf_y11 = projected_fcf[-1] * (1.0 + perpetual_growth_rate)
    terminal_value = terminal_fcf_y11 / (safe_wacc - perpetual_growth_rate)
    pv_of_terminal_value = terminal_value / ((1.0 + safe_wacc) ** total_forecast_years)

    # Enterprise-to-Equity Bridge
    enterprise_value = pv_of_fcf + pv_of_terminal_value
    if info.get("totalCash") is None or total_debt is None:
        raise ValuationError("Reported cash and debt are required for the equity bridge.")
    total_cash = float(info["totalCash"])
    total_debt_val = float(total_debt)
    if not all(isfinite(value) and value >= 0 for value in (total_cash, total_debt_val)):
        raise ValuationError("Invalid cash or debt in equity bridge.")
    equity_value = enterprise_value + total_cash - total_debt_val


    intrinsic_value_per_share = float(equity_value / shares_outstanding)

    if not return_details:
        return intrinsic_value_per_share

    projection_df = pd.DataFrame(schedule_rows)
    ev_bridge = {
        "base_fcf": latest_fcf,
        "effective_wacc": safe_wacc,
        "pv_10yr_fcf": pv_of_fcf,
        "terminal_fcf_y11": terminal_fcf_y11,
        "undiscounted_terminal_value": terminal_value,
        "pv_terminal_value": pv_of_terminal_value,
        "tv_pct_of_ev": (pv_of_terminal_value / enterprise_value * 100.0) if enterprise_value > 0 else 0.0,
        "enterprise_value": enterprise_value,
        "plus_cash": total_cash,
        "less_debt": total_debt_val,
        "net_debt": total_debt_val - total_cash,
        "equity_value": equity_value,
        "shares_outstanding": shares_outstanding,
        "intrinsic_value_per_share": intrinsic_value_per_share,
    }

    return intrinsic_value_per_share, projection_df, ev_bridge