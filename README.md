# FinEnginePy

**Equity valuation and portfolio screening · v1.0 deployed · v1.0.1 under review**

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

**Model selection.** The router accepts equity and ADR profiles and rejects unsupported instruments such as ETFs and indices. Recognized financial institutions need a positive dividend to enter the dividend model. Other companies need positive latest reconciled free cash flow to the firm (FCFF) and a positive share count to enter DCF.

**Cash flow basis.** FCFF is operating profit after normalized tax, plus depreciation and amortization, less capital spending and the increase in operating working capital. The provider's cash-flow statement reports the working-capital adjustment with its cash-flow sign. An alternative calculation uses operating cash flow less capital spending plus after-tax interest explicitly classified as operating. An explicitly reported zero qualifies. Missing classification, total interest expense or reported FCF alone cannot establish FCFF. Missing material inputs stop the valuation when neither method is available. Historical reported FCF and the descriptive FCF margin remain separate from the DCF baseline.

**Three-stage DCF.** Years 1–5 use the selected growth rate. Growth fades toward the perpetual rate over years 6–10. Year 11 cash flow anchors the perpetuity. The engine discounts forecast cash flows and terminal value at the greater of WACC and perpetual growth plus one percentage point.

- WACC combines CAPM cost of equity and after-tax cost of debt using capital weights. The optional live-rate control uses the latest available `^TNX` close, converted from percent to decimal and cached for 30 minutes. [config.yaml](config.yaml) supplies the fallback rate.
- Equity value equals enterprise value plus cash less debt. The simplified bridge treats reported cash as excess and outstanding debt as the senior claim. It cannot separately identify operating cash needs, preferred stock, minority interests or other senior claims. Dividing by shares outstanding gives the per-share estimate. The terminal exposes each step alongside the ten-year schedule.

**Dividend discount model.** The DDM discounts five years of projected dividends and a terminal dividend perpetuity at CAPM cost of equity. The cost of equity must exceed terminal growth.

**Peer comparables.** The engine excludes the target from peer medians. Trailing P/E, forward P/E and P/FCF scale the target share price directly. EV/EBITDA uses a separate calculation.

```text
Implied EV          = median peer EV/EBITDA × target EBITDA
Implied share price = (implied EV − total debt + cash) / shares outstanding
```

The result averages available per-share estimates. Incomplete EV bridge inputs exclude that estimate from the blend. For example, a 12× median on 100 of EBITDA implies 1,200 of EV. With 200 of net debt and 10 shares, equity is worth 100 per share.

**Uncertainty.** The vectorized Monte Carlo engine runs 1,000 trials with a default seed of 42. It varies the discount rate, initial growth and terminal growth with standard deviations of 75, 200 and 35 basis points respectively. DCF trials use the cash and debt bridge when available. DDM trials discount five dividends and the year-six perpetuity. Simulated terminal growth is bounded at 0.5% and 4.5%, and DDM omits draws with cost of equity at or below terminal growth. The 10th, 50th and 90th percentiles describe sensitivity to the model assumptions.

## Security and operating limits

- **Session isolation.** Each Streamlit session owns its Supabase client and JWT. Ledger requests refresh tokens within 60 seconds of expiry. Failed refresh clears authentication state and stops the request. PostgreSQL RLS must enforce `auth.uid() = user_id`.
- **Abuse controls.** Five failed sign-ins trigger a five-minute lockout per normalized email. Reset requests are limited to three per 15 minutes and return a neutral confirmation. SQLite stores hashed email identifiers and expiring reservations in `~/.finengine/attempts.sqlite3`. Workers sharing that file share limits. Independent hosts do not.
- **Inputs and exports.** Tickers use a ten-character allowlist. Peer lists are normalized, deduplicated and capped. Ledger CSV and batch Excel exports neutralize formula prefixes in untrusted text. Web exports use in-memory buffers with zero export-file disk I/O. The PDF renderer closes its Matplotlib figure even on failure.
- **Resource limits.** Each of the five market-data caches holds at most 100 entries. The cap limits entry count, not total memory consumption.

### Ledger verification

The v1.0 audit reported 7/7. Its exception handling could count operational errors as denials. Historical observations include an owner with one row and a second account with an empty ledger. A fresh controlled API test remains outstanding. The ignored local utility reads existing data only. PASS requires explicit evidence, FAIL records a violation, ERROR records incomplete execution, and SKIP records an absent prerequisite. A mandatory skip or error produces a nonzero exit. Mutation checks require an authorized isolated fixture.

### Password recovery configuration

Set the top-level Streamlit secret `RECOVERY_URL = "https://finengine.streamlit.app/?recover=1"` on staging. An empty or invalid setting prevents the reset request. When the setting is absent, production uses its existing URL below. In Supabase Authentication URL Configuration, allow each exact recovery URL, including the production URL `https://finengine-6o7kmaiw25m3fyj3xxohtk.streamlit.app/?recover=1`. In the **Reset Password** email template, link “Choose a new password” to `{{ .RedirectTo }}` and display the one-time code `{{ .Token }}`. The default confirmation link consumes the code and is incompatible with this form. Apply both settings together and verify delivery using an authorized test inbox. [Supabase email templates](https://supabase.com/docs/guides/auth/auth-email-templates)

The recipient opens the app link and submits the account email, code and confirmed new password. The app requires at least eight characters with uppercase, lowercase and a digit. A dedicated SDK client calls `verify_otp` with recovery type, updates the password, and attempts local sign-out before disposal. The recovery form gates all terminal pages until exit. A fresh sign-in is required after success. [Supabase Python verify OTP](https://supabase.com/docs/reference/python/auth-verifyotp)

## Local setup

Use Python 3.12 from the repository root. The runtime manifest pins the ten direct dependencies. The constraints file records the 69 transitive runtime versions resolved on the tested host. Platform-specific dependencies selected only on Linux still require a Cloud build check. The test manifest adds the tested pytest version.

```bash
python3.12 -m venv venv
./venv/bin/python -m pip install -r requirements-test.txt
./venv/bin/python -m pip install -e . --no-deps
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
