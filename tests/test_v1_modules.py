from io import BytesIO
import sys

sys.path.append("src")

import numpy as np
import openpyxl
import pandas as pd

from finenginepy.comps import _extract_multiples, get_default_peers
from finenginepy.monte_carlo import run_monte_carlo_simulation
from finenginepy.pipeline import generate_excel_workbook


def test_monte_carlo_distribution_and_guardrails():
    """Verifies 1,000-trial output shape, percentile ordering, and zero-input guardrails."""
    res = run_monte_carlo_simulation(
        base_intrinsic_val=150.0,
        base_discount_rate=0.09,
        base_stage1_growth=0.10,
        base_terminal_growth=0.025,
        current_price=140.0,
        n_simulations=1000,
        seed=42,
    )
    assert len(res["simulated_values"]) == 1000
    assert res["p10_bear"] < res["p50_median"] < res["p90_bull"]
    assert 0.0 <= res["prob_undervalued"] <= 100.0

    # Edge-case guardrail check for invalid/zero intrinsic value
    edge_res = run_monte_carlo_simulation(0.0, 0.09, 0.08, 0.025, 100.0)
    assert len(edge_res["simulated_values"]) == 0
    assert edge_res["p50_median"] == 0.0


def test_peer_comps_extraction_and_outlier_filtering():
    """Verifies peer selection, P/FCF derivation, and extreme multiple filtering (>250x)."""
    peers = get_default_peers("AAPL", "Technology", max_peers=4)
    assert "AAPL" not in peers
    assert len(peers) == 4

    mock_info = {
        "shortName": "Mock Tech Corp",
        "currentPrice": 200.0,
        "marketCap": 500_000_000_000,
        "freeCashflow": 25_000_000_000,  # Implies 20.0x P/FCF
        "trailingPE": 28.5,
        "forwardPE": 24.0,
        "enterpriseToEbitda": 310.0,  # Outlier > 250x should be filtered to NaN
    }
    row = _extract_multiples("MOCK", preloaded_info=mock_info)
    assert row["Ticker"] == "MOCK"
    assert row["Price"] == 200.0
    assert row["Trailing P/E"] == 28.5
    assert row["P/FCF"] == 20.0
    assert np.isnan(row["EV/EBITDA"])


def test_in_memory_excel_workbook_generation():
    """Verifies that the 4-tab institutional Excel export generates valid .xlsx bytes."""
    sens_df = pd.DataFrame({"2.0%": [140.0, 150.0], "2.5%": [145.0, 158.0]}, index=["8.5%", "9.0%"])
    comps_df = pd.DataFrame([{"Ticker": "AAPL", "Price": 220.0, "Trailing P/E": 32.1}])
    clean_df = pd.DataFrame({"Revenue": [380e9, 391e9], "Free Cash Flow": [99e9, 108e9]})

    excel_bytes = generate_excel_workbook(
        ticker="AAPL",
        model_route="DCF",
        current_price=220.0,
        intrinsic_val=195.0,
        cost_of_capital=0.092,
        sensitivity_df=sens_df,
        comps_df=comps_df,
        clean_data=clean_df,
    )

    assert isinstance(excel_bytes, bytes)
    assert len(excel_bytes) > 1000

    wb = openpyxl.load_workbook(BytesIO(excel_bytes))
    assert wb.sheetnames == [
        "Executive Summary",
        "Sensitivity Matrix",
        "Peer Comparables",
        "Historical Financials",
    ]