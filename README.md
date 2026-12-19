# FinEnginePy

**Equity valuation and portfolio screening · v1.0 release candidate**

FinEngine turns company financials and analyst assumptions into a per-share estimate. The Streamlit terminal exposes the forecast, discount rate and enterprise-to-equity reconciliation behind each DCF result. Analysts can compare peers, screen up to 15 symbols and review their own valuation history.

## Architecture

| Layer | Responsibility | Implementation |
| --- | --- | --- |
| Terminal | Model controls, cash flow schedules, sensitivity tables and downloads | `app.py`, Plotly, Streamlit |
| Research workflow | Batch screening, rejection reasons, ledger filters and export | [Batch Screener](pages/2_Batch_Screener.py), [Audit Ledger](pages/1_Audit_Ledger.py) |
| Market data | Fetch statements and metadata, normalize financials and validate inputs | `yfinance`, pandas, [data_fetcher.py](src/finenginepy/data_fetcher.py), [guards.py](src/finenginepy/guards.py) |
| Glass-box models | Forecast cash flows, discount dividends, benchmark peers and simulate uncertainty | [Python engines](src/finenginepy/), NumPy |
| Identity and storage | Authenticate users and restrict ledger access by owner | [db.py](src/finenginepy/db.py), Supabase Auth, PostgreSQL row-level security |
| Reporting | PDF tear-sheet and four-sheet Excel workbook | [pipeline.py](src/finenginepy/pipeline.py), ReportLab, OpenPyXL |

## Valuation methodology

**Model selection.** The router accepts equity and ADR profiles and rejects unsupported instruments such as ETFs and indices. Recognized financial institutions need a positive dividend to enter the dividend model. Other companies need positive latest free cash flow and a positive share count to enter DCF.

**Three-stage DCF.** Years 1–5 use the selected growth rate. Growth fades toward the perpetual rate over years 6–10. Year 11 cash flow anchors the perpetuity. The engine discounts forecast cash flows and terminal value at the greater of WACC and perpetual growth plus one percentage point.

- WACC combines CAPM cost of equity and after-tax cost of debt using capital weights. The optional live-rate control uses the latest available `^TNX` close, converted from percent to decimal and cached for 30 minutes. [config.yaml](config.yaml) supplies the fallback rate.
- Equity value equals enterprise value plus cash less debt. Dividing by shares outstanding gives the per-share estimate. The terminal exposes each step alongside the ten-year schedule.

**Dividend discount model.** The DDM discounts five years of projected dividends and a terminal dividend perpetuity at CAPM cost of equity. The cost of equity must exceed terminal growth.

**Peer comparables.** The engine excludes the target from peer medians. Trailing P/E, forward P/E and P/FCF scale the target share price directly. EV/EBITDA uses a separate calculation.

```text
Implied EV          = median peer EV/EBITDA × target EBITDA
Implied share price = (implied EV − total debt + cash) / shares outstanding
```

The result averages available per-share estimates. Incomplete EV bridge inputs exclude that estimate from the blend. For example, a 12× median on 100 of EBITDA implies 1,200 of EV. With 200 of net debt and 10 shares, equity is worth 100 per share.

**Uncertainty.** The vectorized Monte Carlo engine runs 1,000 trials with a default seed of 42. It varies the discount rate, initial growth and terminal growth with standard deviations of 75, 200 and 35 basis points respectively. DCF trials use the cash and debt bridge when available. Otherwise the simulation scales the base estimate. The 10th, 50th and 90th percentiles describe sensitivity to the model assumptions.

## Security and operating limits

- **Session isolation.** Each Streamlit session owns its Supabase client and JWT. Ledger requests refresh tokens within 60 seconds of expiry. Failed refresh clears authentication state and stops the request. PostgreSQL RLS must enforce `auth.uid() = user_id`.
- **Abuse controls.** Five failed sign-ins trigger a five-minute lockout per normalized email. Reset requests are limited to three per 15 minutes and return a neutral confirmation. SQLite stores hashed email identifiers and expiring reservations in `~/.finengine/attempts.sqlite3`. Workers sharing that file share limits. Independent hosts do not.
- **Inputs and exports.** Tickers use a ten-character allowlist. Peer lists are normalized, deduplicated and capped. Ledger CSV and batch Excel exports neutralize formula prefixes in untrusted text. Web exports use in-memory buffers with zero export-file disk I/O. The PDF renderer closes its Matplotlib figure even on failure.
- **Resource limits.** Each of the five market-data caches holds at most 100 entries. The cap limits entry count, not total memory consumption.

### Ledger verification

The prior live audit recorded **7/7 checks passed**. It covered HTTPS, key privilege, anonymous SELECT, INSERT, UPDATE and DELETE restrictions, and rejection of an authenticated insert with a spoofed owner ID. This result applies to the project tested at that time.

The optional eighth check uses two distinct accounts. It confirms A can see an existing ledger row, B sees no A rows, and A still sees its own data afterward. Live Test 8 remains pending. The local audit utility is excluded from Git.

## Local setup

Use Python 3.12 from the repository root. The runtime dependencies in `requirements.txt` are unpinned. The following commands create a local environment and install the package and test runner.

```bash
python3.12 -m venv venv
./venv/bin/python -m pip install -r requirements.txt
./venv/bin/python -m pip install -e . pytest
```

Run the offline suite without Supabase credentials or market-data access.

```bash
./venv/bin/python -m pytest
```

For the interactive terminal, use a Supabase project with email authentication and an existing `public.audit_ledger` table. The app writes `user_id`, `ticker`, `model_type`, `market_price`, `intrinsic_value` and `discount_rate`, and reads `created_at`. Enable owner-only read, insert and delete policies and deny anonymous access before connecting the app.

Create the ignored file `.streamlit/secrets.toml` with project-specific values in place of these placeholders. Use a publishable or anonymous key. Never use a privileged service key.

```toml
SUPABASE_URL = "https://PROJECT_REF.supabase.co"
SUPABASE_KEY = "YOUR_PUBLISHABLE_KEY"
```

```bash
./venv/bin/python -m streamlit run app.py
```

Use the sidebar to draft feedback or a bug report on [GitHub Issues](https://github.com/yparv86-ctrl/FinEngine/issues). Reports are public. Omit credentials, account identifiers and portfolio data.

FinEngine is provided for informational and educational research only and does not constitute investment advice.
