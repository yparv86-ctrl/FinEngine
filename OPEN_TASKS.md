# FinEngine open work

Use this as the shared checklist for stabilization and Phase 2. Append newly discovered unfinished checks here. Record evidence beside each item and review the checkboxes together at closeout. Keep credentials and test identifiers out of this file.

## v1.0.1 release validation

- [ ] Verify the hosted staging branch and deployed revision against 6ba548d or its approved successor. Confirm a healthy hosted build and identify the Supabase project used by each hosted app.
- [ ] Save and read back the staging RECOVERY_URL and exact allowed redirect. Verify Site URL and production compatibility before changing a shared reset template. Verify the template displays the code and links to the recovery form.
- [ ] Complete staging recovery with one fresh email. Earlier mail arrived but redirected to localhost with otp_expired. Verify code acceptance, password update, deliberate logout, fresh login, previous-password and code-reuse rejection, recovery cleanup, ledger isolation and sanitized logs.
- [ ] Add or verify the missing reverse API ownership check. Use two independently authenticated staging clients and known owned records. Record both successful own reads and both filtered or explicitly denied cross-reads.
- [ ] Measure ledger counts before and after one explicit success, slider changes, all downloads (including main XLSX) and one explicit failure. Verify the owner can read the new row and active results survive downloads. Earlier PDF, main XLSX, batch XLSX and CSV artifact inspections passed.
- [ ] Confirm feedback links open the correct draft without submitting. Exercise network/database failure handling in a controlled environment and verify safe errors and ledger behavior.
- [ ] Verify or document hosted SQLite state loss across replacement and its impact on throttling. Independent hosts have separate state.
- [ ] Reconcile the uncommitted handoff and audit-test edits in the stabilization checkout. Record final suite, pip check and hosted evidence. Review pending checks together before any approved merge, tag and production rollout.

## Phase 2

- [ ] Integrate explicit exchange selection into terminal, peer and batch inputs. Validate provider identifiers and dual listings, handle empty results, and preserve US behavior. Offline symbol builder started on this branch.
- [ ] Validate data rights, coverage, reporting periods and units against published Indian statements. Distinguish exchange, quote currency and statement currency. Specify missing-data and FX behavior.
- [ ] Validate INR discount assumptions, tax, country risk, terminal growth, FCFF and DDM inputs against independent fixtures. Prevent Indian valuations from inheriting the US Treasury feed or USD defaults.
- [ ] Integrate market context into valuation, sensitivity, Monte Carlo, peer selection, audit records and exports. Replace hard-coded dollar labels and reconcile INR/crore outputs across all surfaces. Test staged US and Indian workflows.
- [ ] Scope and validate additional valuation models individually, beginning with residual income and reverse DCF subject to data coverage.
- [ ] Prototype and test the terminal redesign for navigation, units, accessibility, downloads and session continuity.
- [ ] Implement CI/CD, staging checks, observability and rollback. Scope admin access, audit logging and tenant-isolation tests.
- [ ] Measure replica count, contention and state loss. Record the PostgreSQL/Redis decision; implement shared storage only if evidence warrants it.
- [ ] Assess billing demand, data rights, eligibility and costs before implementing entitlements and billing operations.
- [ ] Reconcile Phase 2 branch with the eventual approved stabilization revision and complete joint checklist review.

### Branch evidence for the joint review

- Research Scenarios is a gated Streamlit page with US/NSE/BSE inputs. Residual income (clean surplus, zero residual income beyond the forecast), constant-growth reverse FCFF DCF, and the existing three-stage DCF accept explicit same-currency assumptions. DCF results include a schedule, bridge and in-memory scenario workbook. Input figures are illustrative until the analyst replaces them. Review full production routing, report parity, model versioning, accessibility and live flows before sign-off.
- Manual provider coverage check for FY ending March 31, 2025: RELIANCE.NS confirmed NSI and INR for quote and statements. The 500325.BO response lacked exchange and currency. Neither annual statement response supplied Total Revenue. These observations describe this provider run only. Reconciliation target: consolidated revenue from operations of INR 980,136 crore in the [issuer's FY25 audited statement](https://www.ril.com/sites/default/files/2025-08/RIL-Integrated-Annual-Report-2024-25.pdf#page=100). Compare identical periods, consolidation basis and units before enabling automatic valuations. Secure appropriate feed rights for intended use before public distribution.
- The research page can check provider coverage on demand. US terminal/batch/CLI inputs reject Indian provider suffixes so these cannot silently use the US Treasury assumption. The Indian DCF example of 100 crore constant annual FCFF, 10% WACC, no net debt and 10 crore shares reconciled to INR 100/share.
- GitHub Actions offline CI definition added for Python 3.12 with read-only repository access. Local suite passed. Remote Linux installation, Actions execution, staging delivery and rollback drill remain unverified.
- Retain host-local SQLite pending workload measurements. For admin and billing, confirm roles, permitted operations, billing provider/account, approved prices, entitlement rules, retention and licensed data coverage before connecting real accounts. No customer billing or admin privileges have been provisioned.

- Local milestone 5196776: 114 offline tests passed. See HANDOFF.md for issuer revenue controls, terminal/batch INR paths, standard exports and ledger encoding. Pending: additional issuers, provider/FCFF reconciliation, hosted schema acceptance, populated INR sensitivities and peer coverage, hosted export inspection and deployment.

## Free beta closeout

- [x] Adopt the free beta with illustrative or user-entered figures. Dedicated Streamlit entry point: beta_app.py. Single-page navigation limits this deployment to Research Scenarios. There is no payment integration. Use the staging auth configuration and verify the hosted app before inviting users.
- [x] Set ₹399/month as the price to test for individual researchers. Free includes single-company scenarios and a workbook of the user's DCF inputs/results. Proposed Pro benefits are repeated comparisons, saved scenarios and permitted exports. Only offer provider fields under a written licence covering that use.
- [x] Shortlist [Accord Fintech](https://www.accordfintech.com/static/ace-data-feed.aspx) and [Global Datafeeds](https://globaldatafeeds.in/fundamental-data-apis/) for the same evaluation. Product listings establish candidates only.
- [x] Define the supplier comparison. Ask both for NSE/BSE closing prices, corporate actions and consolidated annual statements, fixed and per-user fees, historical depth, corrections and identifiers. Request written terms for hosted display, snapshot retention, derived valuations, XLSX/PDF downloads, client sharing, attribution and termination. Supply a sample workbook and ask which fields a subscriber may give a client. Evaluate US rights separately.
- [x] Define the pilot. Ask each researcher to complete a second company valuation, change an assumption, export the workbook and explain the result. Record task completion, repeat use, blockers and whether they would pay ₹399/month. Record aggregate counts without storing financial inputs. Compare net monthly proceeds after taxes, fees and variable costs with fixed feed costs divided by realistic paying users.
- [ ] Obtain the two written quotes and sample feeds; compare both on the same issuers, periods, consolidated revenue, FCFF inputs, missing values and licensing terms. Select a provider only after the data and rights pass.
- [x] Deploy the [pilot app](https://finengine-pilot.streamlit.app). The owner confirmed deployment and showed a signed-in session on the pilot host.
- [x] The owner cross-checked the pilot connection and confirmed it uses the intended staging Supabase project (`datjerjxlsyyggtobrcw`).
- [x] Check the hosted NSE example and its downloaded workbook. The screenshots show INR 614.4567 crore of forecast value plus INR 385.5433 crore of terminal value. With zero cash and debt and 10 crore shares, the app and workbook both show INR 100 per share. The workbook labels the market NSE, currency INR and amount units crore.
- [x] Owner confirmed the signed-out direct-link check and the hosted USD example and workbook.
- [ ] Run the researcher pilot and review repeat use, willingness to pay and actual costs before enabling billing.

### Local engineering checks completed

- [x] Tested the NSE/BSE identifier builder and rejection of conflicting listings.
- [x] Reconciled FY24 and FY25 Reliance consolidated revenue across issuer filings; tested the INR validation path with controlled inputs.
- [x] Tested residual income and reverse DCF against independent examples and the research page.
- [x] Tested terminal and batch INR results, crore workbook scaling and the ledger save call locally.
- [x] Added offline CI configuration and ran the full local suite on the pilot branch: 115 passed.


### Tasks 4–8 review · December 22

- [x] **Passed — controlled INR calculation.** Terminal, batch, local saved payload, PDF and standard Excel evidence are in HANDOFF.md. The hosted research workbooks passed for both currencies.
- [ ] **Blocked — standard hosted parity and Task 3.** Deployment owner: identify an authorized standard-terminal staging deployment and controlled fixture; measure ledger count around one explicit save and inspect the owned row. Vendor liaison: obtain licensed sample statements and reconcile real FCFF separately.
- [ ] **Deferred — Indian peers.** Empty peer input/sheet on INR route. Modeling reviewer needs a licensed comparable universe and net-debt controls.
- [ ] **Deferred — Indian sensitivity.** INR route supplies an empty sensitivity frame. Reviewer needs independently reconciled INR grids before enabling this sheet.
- [ ] **Deferred — Indian Monte Carlo.** Indian terminal calls deterministic DCF only. Reviewer needs agreed INR distributions and percentile fixtures.
- [ ] **Deferred — Indian dividend model.** Filing route accepts only DCF; reviewer needs dividend coverage and an INR cost-of-equity fixture. US entry rejects Indian provider suffixes. Keep the pilot on entered values.
- [x] **Passed — scenario edit and download.** Desktop USD FCFF 100 → 120 million, displayed 150.25 → 180.31; new downloaded workbook matched. Controlled INR and retained input/output rerun tests passed locally.
- [ ] **Blocked — usability and feedback.** QA: run full keyboard-only traversal with visible focus on desktop and narrow mobile viewport; the desktop check used pointer selection for the download. Pilot coordinator: collect aggregate completion, repeat use and stated price responses separately from purchases.
- [x] **Passed — local integration and candidate CI.** 116 tests, dependency consistency and diff checks passed. GitHub validated candidate 72bb359 in [Actions](https://github.com/yparv86-ctrl/FinEngine/actions/runs/51131843254).
- [ ] **Blocked — staging rollback.** Deployment owner: confirm pilot URL, beta_app.py, branch and exact deployed SHA in Cloud settings. Establish a known-good hosted SHA, restore it on staging and calculate, restore candidate and calculate again. Final deployed SHA unknown.
- [ ] **Deferred — admin and Redis.** Owner: approve a role/permission matrix and staging identities before testing grants/denials. Operator: measure replica count, overlapping writes and limiter state before/after replacement. No measured need for shared storage yet.
- [ ] **Blocked — economics and rights.** Accord Fintech and Global Datafeeds each have unknown fixed fees, per-user charges, usage caps, hosted display, retention, downloads and client-sharing permissions. Vendor liaison: obtain written quotes covering each item. No collected demand/purchase evidence available for either comparison. For tax-inclusive ₹399, monthly contribution C = 399/(1+t) minus payment fees per charge, per-user vendor fee and other per-user monthly costs; t is the applicable tax rate. With positive C, required subscribers = ceiling(total monthly fixed fees / C). At C ≤ 0, additional users cannot cover positive fixed costs. Owner: confirm tax treatment, fee basis, quote and pilot demand. Billing and Pro Deferred until plan approval and written rights.
- [ ] **Blocked — stabilization live checks.** Account owner: earlier recovery email arrived; verify updated password, fresh login, old-password rejection and consumed-code rejection privately in staging. QA: authenticate two independent test clients, verify each known own row and both cross-reads. Operator: verify restart/replacement storage behavior. Joint review follows these checks.
