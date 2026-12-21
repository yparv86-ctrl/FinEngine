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
- [ ] Deploy beta_app.py to a designated pilot app. Verify authentication, direct-link restrictions, both currencies and the downloaded workbook there. Conduct the pilot and review actual costs and repeat use before enabling billing.

### Local engineering checks completed

- [x] Tested the NSE/BSE identifier builder and rejection of conflicting listings.
- [x] Reconciled FY24 and FY25 Reliance consolidated revenue across issuer filings; tested the INR validation path with controlled inputs.
- [x] Tested residual income and reverse DCF against independent examples and the research page.
- [x] Tested terminal and batch INR results, crore workbook scaling and the ledger save call locally.
- [x] Added offline CI configuration and ran the full local suite on the pilot branch: 115 passed.
