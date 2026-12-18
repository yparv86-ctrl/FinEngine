# HANDOFF.md — FinEnginePy v1.0 Snapshot (Target Launch: Jan 1, 2027)

## 1. Completed & Verified (DO NOT REWRITE)
- **Module 1 — Institutional Deliverables (`src/finenginepy/pipeline.py`):**
  - 4-tab formula-driven OpenPyXL workbook (`Executive Summary`, `Sensitivity Matrix`, `Peer Comparables`, `Historical Financials`) with dark graphite headers, auto-fitted columns, `$B` scaling, and `ISNUMBER`-guarded live margin formulas.
  - 100% in-memory ReportLab PDF tear-sheet (`generate_pdf_bytes`) using `BytesIO` and `ImageReader`. Zero local disk I/O in web routes.
- **Module 2 — Glass-Box Financial Math:**
  - `dcf_model.py`: Slider-driven 3-Stage DCF, `get_wacc_breakdown()`, and `return_details=True` returning 10-year `projection_df` and `ev_bridge`.
  - `comps.py`: Proper EV-to-Equity net-debt bridge on `EV/EBITDA` and direct equity scaling on P/E, Forward P/E, and P/FCF.
  - `monte_carlo.py`: Vectorized 1,000-trial simulation with per-trial Enterprise-to-Equity bridging when balance-sheet inputs are supplied.
- **Module 3 — Stateful Terminal UX (`app.py`):**
  - `st.session_state` persistence (`valuation_active`, `should_log_audit`) so downloads do not wipe screen and slider drags do not duplicate Supabase inserts.
  - 3-tab Glass-Box drawer (`10-Year DCF Cash Flow Schedule`, `Enterprise-to-Equity Bridge`, `WACC & CAPM Decomposition`).
  - Live `^TNX` 10-Year US Treasury yield toggle.
- **Module 4 — Security, Concurrency & Sub-Pages:**
  - `guards.py`: `sanitize_ticker()`, `sanitize_peer_list()`, ETF/ADR filtering, non-dividend financial halt, and non-positive FCF halt.
  - `db.py`: Per-session `get_scoped_client()` (fixes singleton JWT bleed), strict `https://` enforcement, 5-attempt/30s brute-force lockout, password complexity policy, sanitized auth errors.
  - `pages/2_Batch_Screener.py`: Wired with `sanitize_peer_list(..., max_peers=15)`, `sanitize_ticker()`, guardrail isolation log (verified catching `ORCL` negative FCF `-$23,686.00M` and typo `APPL`), `st.session_state` persistence, and formula-injection-safe `.xlsx` export.
  - `pages/1_Audit_Ledger.py`: Startup `init_db()`, `try/except` error hygiene, summary KPIs, ticker/verdict filters, formula-safe CSV export, and two-step purge confirmation.
  - `.streamlit/config.toml`: `showErrorDetails = false`, `toolbarMode = "minimal"`, `enableCORS = true`, `enableXsrfProtection = true`.
  - **Live RLS Audit (`audit_rls_smoke.py`):** 7/7 checks passed (HTTPS, non-`service_role` key, anon `SELECT`/`INSERT`/`UPDATE`/`DELETE` blocked, authenticated cross-tenant `user_id` spoof rejected).
  - **Repository Health:** 0 Pylance errors confirmed on `app.py`, `pipeline.py`, `dcf_model.py`, `monte_carlo.py`, `guards.py`, `db.py`, `pages/1_Audit_Ledger.py`, and `pages/2_Batch_Screener.py`.

## 2. Remaining v1.0 Launch Checklist (Target: Jan 1, 2027)
- [x] Wire `sanitize_ticker` and `sanitize_peer_list` into `pages/2_Batch_Screener.py` (completed & verified).
- [x] Run `audit_rls_smoke.py` verifying anon lockouts and authenticated cross-tenant `user_id` spoof rejection (7/7 passed).

### P0 completed — Dec 18, 2026
- [x] Ignore all `secrets.toml` files, including `.streamlit/.streamlit/secrets.toml`. Neither credentials file was tracked.
- [x] Keep the live `audit_rls_smoke.py` utility local and ignored.
- [x] Run the full post-Module 4 suite. All 17 tests passed offline with `./venv/bin/python -B -m pytest -q -p no:cacheprovider`. This suite does not exercise live tenant isolation.
- [x] Remove four bytecode files and five generated egg-info files from Git tracking. Ignore local `.agents/` and `.claude/` links into the virtual environment.
- [x] Include the Batch Screener, Monte Carlo engine and unit tests in release candidate `0876913`.

GitHub `main` was verified through `794d53d`. That follow-up replaced the live JPM lookup in `test_ddm.py` with deterministic CAPM and dividend valuation assertions and added `tests/test_guards.py` for routing, input validation and cash flow checks. The suite grew from 3 to 17 cases.

### Open launch items
- [ ] Verify two distinct real accounts cannot read each other's rows in `audit_ledger` (optional double-check alongside Test 7) `[VERIFY]`.
- [ ] Confirm `db.py` `except Exception as exc:` signup error refinement (rate-limit / already-registered / paused-DB messages) is saved locally `[VERIFY]`.
- [ ] Confirm `generate_pdf_bytes` in `pipeline.py` has `from reportlab.lib.utils import ImageReader` and zero syntax issues `[VERIFY]`.
- [ ] Add a lightweight in-app **"Submit Feedback / Report Bug"** mechanism (form or link/table) without weakening RLS.
- [ ] Rewrite `README.md` as an institutional/portfolio technical brief (architecture, DCF/DDM routing, Monte Carlo, 7-point RLS audit).
- [ ] Verify final release readiness and tag the approved commit `v1.0`.
- [ ] Deploy to Streamlit Community Cloud and configure `SUPABASE_URL` / `SUPABASE_KEY` in the cloud Secrets vault.

## 3. Known Quirks & Past Bugs (Do Not Reintroduce)
- **Excel `#VALUE!` on Missing Historical Revenue:** Row 5 (`2022-09-30`) used `"—"` for missing Revenue; Excel evaluates `"—" > 0` as `TRUE`. Keep `ISNUMBER(...)` guards on margin formulas in `pipeline.py`.
- **Cross-Tenant JWT Bleed:** Original `db.py` decorated `init_connection()` with `@st.cache_resource` and mutated the global client via `postgrest.auth()`. Keep `get_scoped_client()` in `st.session_state`.
- **Unencrypted HTTP Downgrade:** Original `init_connection()` allowed `http://` URLs through `else`. Keep explicit `http://` rejection.
- **Pylance Union Error in `pipeline.py`:** `run_dcf_valuation()` returns `float | tuple[float, DataFrame, dict]`. Always narrow with `isinstance(dcf_res, tuple)` before passing to `generate_pdf_report()`.
- **Negative FCF DCF Distortion:** `guards.py` previously only printed a warning for `latest_fcf <= 0`, producing negative intrinsic share prices. Must raise `ValuationError`.
- **`yfinance` `None` Metadata:** `info.get("industry", "Unknown")` returns `None` if the key exists with value `None`. Always wrap with `str(info.get("industry") or "Unknown")`.
- **Disk Race Conditions:** `app.py` previously saved `{ticker}_financials.png` and `{ticker}_Valuation_Report.pdf` to disk. Keep 100% `BytesIO`.
- **Partial-Paste Indentation / Swapped File:** `pipeline.py` margin block must stay indented inside the `clean_data.iterrows()` loop; verify `dcf_model.py` never gets overwritten with `comps.py`.
- **Supabase Signup Failures:** Free-tier projects pause after 7 days of inactivity, and built-in email confirmation hits ~2–3/hr rate limits.

## 4. Feature Freeze — Parked for v1.1+ (DO NOT BUILD YET)
- NSE/BSE Indian equity market expansion.
- Additional valuation models (beyond 3-Stage DCF, DDM, Peer Comps, Monte Carlo).
- Major UI theme overhauls beyond "Private Wealth Gold".
- Automated CI/CD pipelines, multi-user admin dashboards, or enterprise billing.
