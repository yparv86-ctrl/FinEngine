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
│   ├── data_fetcher.py            # `fetch_raw_data(ticker)`, `clean_financials(inc, bal, cf)`
│   ├── guards.py                  # `ValuationError`, `sanitize_ticker`, `sanitize_peer_list`, `validate_company`
│   ├── dcf_model.py               # `load_macro_assumptions`, `get_wacc_breakdown`, `calculate_wacc`, `run_dcf_valuation`
│   ├── ddm_model.py               # `run_ddm_valuation` (Financials routing)
│   ├── comps.py                   # `SECTOR_PEERS`, `get_default_peers`, `run_peer_comps` (EV/EBITDA net-debt bridge)
│   ├── monte_carlo.py             # `run_monte_carlo_simulation` (1,000-trial vectorized engine, seed=42)
│   ├── sensitivity.py             # `build_sensitivity_matrix`, `build_ddm_sensitivity_matrix`
│   ├── pipeline.py                # `generate_pdf_bytes`, `generate_pdf_report`, `generate_excel_workbook`, `run_pipeline`
│   ├── db.py                      # HTTPS resolver, `get_scoped_client`, `require_auth`, `log_valuation`, ledger CRUD
│   ├── visuals.py                 # Matplotlib CLI chart helper (`plot_financials`)
│   └── screener.py                # Legacy/helper screener module
├── tests/                         # `pytest` suite (e.g., `test_ddm.py`)
└── audit_rls_smoke.py             # Local-only Supabase RLS audit utility, excluded from Git

```

## 3. Security and Release State (December 19, 2026)
- Release commit `a4c4a6b` is on `main` and tagged `v1.0`.
- Streamlit Community Cloud runs `app.py` on Python 3.12. The live app is `https://finengine-6o7kmaiw25m3fyj3xxohtk.streamlit.app/`.
- Cloud secrets use the active FinEngine Supabase HTTPS API URL and a publishable key. Never print or commit secret values. Local `.streamlit/secrets.toml` remains ignored.
- `audit_ledger` has RLS enabled. Authenticated read and write policies check `auth.uid() = user_id`.
- Historical deployed UI observation. Account A owns one valuation row. Account B was authenticated in the deployed app and its Audit Ledger displayed no historical valuations. A read-only Supabase query independently confirmed A has one owned row and B has zero.
- Five failed sign-ins trigger a 300-second per-email lockout. SQLite stores hashed email identifiers and expiry reservations in `~/.finengine/attempts.sqlite3`. Limits are shared by workers on the same host using that file, but not by independent hosts or replicas.
- Password resets are limited to three per email per 15 minutes and return a neutral confirmation. Do not log raw auth exceptions or credentials.
- All five Streamlit data caches use `max_entries=100`. Web PDF and spreadsheet exports remain in-memory using `BytesIO`. Always close the PDF Matplotlib figure in `finally`.
- The reviewed offline suite passed 48 tests on Python 3.12.13. The v1.0 release used unpinned runtime versions.

## 4. Engineering Guardrails
- Preserve the completed valuation math in `dcf_model.py`, `ddm_model.py`, `comps.py`, `monte_carlo.py` and `sensitivity.py`. The scoped EV/EBITDA bridge correction is part of the released implementation.
- Keep per-session Supabase clients and JWT state in `st.session_state`. Never cache clients, JWTs or user sessions with `st.cache_resource`.
- Do not weaken RLS or modify Supabase SQL schemas without explicit user approval. Keep `.env`, all secrets files and `audit_rls_smoke.py` out of Git.
- Keep exports formula-safe, enforce ticker and peer validation, retain positive FCF and share-count checks, and handle nullable company metadata.
- Keep unit tests offline. Live RLS checks must distinguish policy denials from network failures. A controlled API check requires distinct authenticated accounts and an existing owner row.
- Respect the v1.0 feature freeze. Defer Indian market coverage, additional models, major theme changes, CI/CD, admin dashboards and billing.


## v1.0.1 patch invariants

- Calculate FCFF before applying WACC. Preserve missing observations, the signed working-capital adjustment, the year-eleven perpetuity and the one-percentage-point DCF rate floor. Document bridge limitations and preserve dividend routing.
- Use an isolated Supabase client for recovery. Keep recovery credentials out of query strings, shared cache, ordinary application sessions and logs.
- Record one successful explicit valuation after report generation. Slider and download reruns must preserve the result without logging it again.
- Run the offline regression suite and dependency checks in Python 3.12. Production mutation probes are prohibited. A skipped mandatory RLS check blocks certification.
