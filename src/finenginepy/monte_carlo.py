import numpy as np


def run_monte_carlo_simulation(
    base_intrinsic_val: float,
    base_discount_rate: float,
    base_stage1_growth: float,
    base_terminal_growth: float,
    current_price: float,
    n_simulations: int = 1000,
    seed: int = 42,
    base_fcf: float | None = None,
    total_cash: float = 0.0,
    total_debt: float = 0.0,
    shares_outstanding: float | None = None,
    dividend_per_share: float | None = None,
) -> dict:
    """
    Runs a 1,000-trial vectorized Monte Carlo simulation perturbing discount rate,
    Stage 1 growth, and perpetual growth.
    """
    if base_intrinsic_val <= 0 or base_discount_rate <= 0:
        return {
            "simulated_values": np.array([]),
            "p10_bear": 0.0,
            "p50_median": 0.0,
            "p90_bull": 0.0,
            "prob_undervalued": 0.0,
        }

    rng = np.random.default_rng(seed)

    r_sim = rng.normal(loc=base_discount_rate, scale=0.0075, size=n_simulations)
    g1_sim = rng.normal(loc=base_stage1_growth, scale=0.0200, size=n_simulations)
    g_term_sim = rng.normal(loc=base_terminal_growth, scale=0.0035, size=n_simulations)

    g_term_sim = np.clip(g_term_sim, 0.005, 0.045)
    if dividend_per_share is None:
        r_sim = np.maximum(r_sim, g_term_sim + 0.01)
    else:
        valid = r_sim > g_term_sim
        r_sim, g1_sim, g_term_sim = r_sim[valid], g1_sim[valid], g_term_sim[valid]

    def _unit_present_value(r, g1, g_term):
        pv_total = np.zeros_like(r, dtype=float)
        cf = np.ones_like(r, dtype=float)

        for t in range(1, 6):
            cf = cf * (1.0 + g1)
            pv_total = pv_total + cf / ((1.0 + r) ** t)

        if dividend_per_share is not None:
            return pv_total + cf * (1 + g_term) / ((r - g_term) * (1 + r) ** 5)

        decay_step = (g1 - g_term) / 5.0
        cur_g = g1.copy()
        for t in range(6, 11):
            cur_g = cur_g - decay_step
            cf = cf * (1.0 + cur_g)
            pv_total = pv_total + cf / ((1.0 + r) ** t)

        tv = (cf * (1.0 + g_term)) / (r - g_term)
        pv_total = pv_total + tv / ((1.0 + r) ** 10)
        return pv_total

    sim_unit_pvs = _unit_present_value(r_sim, g1_sim, g_term_sim)

    if dividend_per_share is not None:
        simulated_values = dividend_per_share * sim_unit_pvs
    elif base_fcf is not None and base_fcf > 0 and shares_outstanding is not None and shares_outstanding > 0:
        sim_ev = base_fcf * sim_unit_pvs
        sim_eq = sim_ev + float(total_cash) - float(total_debt)
        simulated_values = sim_eq / float(shares_outstanding)
    else:
        base_r_safe = max(base_discount_rate, base_terminal_growth + 0.01)
        base_unit_pv = float(
            _unit_present_value(
                np.array([base_r_safe]),
                np.array([base_stage1_growth]),
                np.array([base_terminal_growth]),
            )[0]
        )
        simulated_values = base_intrinsic_val * (sim_unit_pvs / base_unit_pv)

    if not simulated_values.size:
        return dict(simulated_values=simulated_values, p10_bear=float("nan"),
                    p50_median=float("nan"), p90_bull=float("nan"), prob_undervalued=float("nan"))

    p10_bear = float(np.percentile(simulated_values, 10))
    p50_median = float(np.percentile(simulated_values, 50))
    p90_bull = float(np.percentile(simulated_values, 90))
    prob_undervalued = (
        float(np.mean(simulated_values > current_price) * 100.0)
        if current_price > 0
        else 0.0
    )

    return {
        "simulated_values": simulated_values,
        "p10_bear": p10_bear,
        "p50_median": p50_median,
        "p90_bull": p90_bull,
        "prob_undervalued": prob_undervalued,
    }