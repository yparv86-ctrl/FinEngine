# FinEngine | Institutional Equity Valuation & Alpha Screening Terminal

FinEngine is a cloud-native, multi-tenant quantitative valuation platform built in Python. It combines automated **3-Stage Discounted Cash Flow (DCF)** and **Dividend Discount Model (DDM)** routing with live US Treasury yield integration, **1,000-trial Monte Carlo simulations**, **Peer Comparables benchmarking**, and an authenticated **Supabase PostgreSQL** cloud audit ledger.

---

## Core Platform Capabilities

* **Automated Institutional Model Routing (`guards.py`):** Evaluates sector classification, capital structure, and dividend history to route standard corporates to a 3-Stage DCF engine and financial institutions (banks/insurers) to a multi-stage DDM engine.
* **Live Macro Risk-Free Rate Feed (`^TNX`):** Dynamically ingests the live CBOE 10-Year US Treasury Note yield via `yfinance` to calibrate WACC and CAPM Cost of Equity in real time, with automatic fallback to `config.yaml`.
* **1,000-Trial Monte Carlo Simulation (`monte_carlo.py`):** Runs vectorized stochastic perturbations across discount rates ($\pm 75\text{ bps}$), Stage 1 growth ($\pm 200\text{ bps}$), and perpetual growth ($\pm 35\text{ bps}$) to derive 10th Percentile (Bear), 50th Percentile (Base Median), and 90th Percentile (Bull) fair-value distributions.
* **Peer Comparables & Relative Valuation (`comps.py`):** Benchmarks target equities against curated or custom sector peers across **Trailing P/E**, **Forward P/E**, **EV/EBITDA**, and **P/FCF**, computing sector medians and an implied relative share price.
* **Multi-Asset Batch Alpha Screener (`pages/2_Batch_Screener.py`):** Scans institutional equity baskets simultaneously, ranking assets by Intrinsic Value Spread (%) with one-click `.xlsx` alpha matrix exports.
* **Multi-Tenant Cloud Security (`db.py`):** Powered by **Supabase Auth** and **PostgreSQL Row-Level Security (RLS)** (`auth.uid() = user_id`), ensuring every analyst's historical valuation audit ledger is encrypted and isolated.
* **Institutional Export Suite (`pipeline.py`):** Generates executive **ReportLab PDF Tear-Sheets** and in-memory **4-Tab Excel Models (`.xlsx`)** (Executive Summary, 2D Sensitivity Matrix, Peer Comparables, and Historical Financials).

---

## Repository Architecture

```text
FinEnginePy/
├── .streamlit/
│   ├── config.toml              # Private Wealth Gold dark theme configuration
│   └── secrets.toml             # Local Supabase credentials (git-ignored)
├── pages/
│   ├── 1_Audit_Ledger.py        # Authenticated cloud valuation history & purge controls
│   └── 2_Batch_Screener.py      # Multi-ticker intrinsic alpha scanner & ranking engine
├── src/finenginepy/
│   ├── comps.py                 # Sector peer multiples & implied relative valuation engine
│   ├── data_fetcher.py          # Yahoo Finance ledger ingestion & sanitization
│   ├── db.py                    # Supabase PostgreSQL client, RLS auth portal & logging
│   ├── dcf_model.py             # WACC calculation & 3-Stage DCF valuation engine
│   ├── ddm_model.py             # CAPM Cost of Equity & multi-stage Dividend Discount engine
│   ├── guards.py                # Institutional guardrails & model routing logic
│   ├── monte_carlo.py           # 1,000-trial vectorized stochastic simulation engine
│   ├── pipeline.py              # Executive PDF tear-sheet & 4-tab Excel workbook builders
│   ├── screener.py              # CLI batch valuation screening module
│   ├── sensitivity.py           # 2D WACC/Ke vs. Terminal Growth sensitivity matrices
│   └── visuals.py               # Matplotlib financial trajectory chart generator
├── tests/
│   ├── test_v1_modules.py       # Unit tests for Monte Carlo, Peer Comps & Excel export
│   └── ...
├── app.py                       # Primary Streamlit valuation terminal
├── config.yaml                  # Baseline macroeconomic assumptions
├── requirements.txt             # Production Python dependencies
└── setup.py                     # Package installation manifest