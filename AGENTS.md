# AGENTS.md — FinEnginePy Engineering Spec

## 1. Project Overview & Tech Stack
- **Product:** FinEngine (`FinEnginePy`) — multi-tenant institutional equity valuation terminal with automated model routing, glass-box cash flow schedules, and encrypted cloud audit logging.
- **Target Standard:** Enterprise/portfolio-grade rigor; zero black-box math or prototype shortcuts.
- **Core Stack:**
  - **Runtime / UI:** Python 3.12 (`./venv/bin/python`), Streamlit (multi-page app + `st.session_state`), Plotly, Matplotlib (PDF charts only).
  - **Database / Auth:** Supabase PostgreSQL (`supabase-py`), strict Row-Level Security (RLS) + per-session JWT binding.
  - **Data / Math:** `yfinance`, `pandas`, `numpy`, `pyyaml`.
  - **Deliverables:** `openpyxl` (formula-driven `.xlsx`), `reportlab` (branded PDF tear-sheets).
  - **Testing / Config:** `pytest`, `config.yaml` (macro assumptions), `.streamlit/config.toml`, `.streamlit/secrets.toml`.

## 2. Architecture & File Map
```text
FinEnginePy/
├── app.py                         # Main terminal: DCF/DDM UI, Glass-Box tabs, Monte Carlo, Comps, exports
├── config.yaml                    # Static macro defaults under `macro` (risk_free_rate, ERP, default_tax_rate)
├── pages/
│   ├── 1_Audit_Ledger.py          # User-isolated valuation history, KPIs, filters, CSV export, 2-step purge
│   └── 2_Batch_Screener.py        # Multi-asset scanner (max 15 tickers), Guardrail Audit Log, Alpha Matrix .xlsx
├── src/finenginepy/
│   ├── data_fetcher.py            # `fetch_raw_data(ticker)`, `clean_financials(inc, bal, cf)` [VERIFY internals]
│   ├── guards.py                  # `ValuationError`, `sanitize_ticker`, `sanitize_peer_list`, `validate_company`
│   ├── dcf_model.py               # `load_macro_assumptions`, `get_wacc_breakdown`, `calculate_wacc`, `run_dcf_valuation`
│   ├── ddm_model.py               # `run_ddm_valuation` (Financials routing) [VERIFY internals]
│   ├── comps.py                   # `SECTOR_PEERS`, `get_default_peers`, `run_peer_comps` (EV/EBITDA net-debt bridge)
│   ├── monte_carlo.py             # `run_monte_carlo_simulation` (1,000-trial vectorized engine, seed=42)
│   ├── sensitivity.py             # `build_sensitivity_matrix`, `build_ddm_sensitivity_matrix` [VERIFY internals]
│   ├── pipeline.py                # `generate_pdf_bytes`, `generate_pdf_report`, `generate_excel_workbook`, `run_pipeline`
│   ├── db.py                      # HTTPS resolver, `get_scoped_client`, `require_auth`, `log_valuation`, ledger CRUD
│   ├── visuals.py                 # Matplotlib CLI chart helper (`plot_financials`) [VERIFY internals]
│   └── screener.py                # Legacy/helper screener module [VERIFY if still imported]
├── tests/                         # `pytest` suite (e.g., `test_ddm.py`) [VERIFY full file list]
└── audit_rls_smoke.py             # Live 7-check Supabase RLS smoke test (keep out of prod commits)