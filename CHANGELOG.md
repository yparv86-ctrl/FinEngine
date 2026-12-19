# v1.0.1 — unreleased

Review of v1.0 (a4c4a6b): data_fetcher.clean_financials passed reported FCF or CFO less CapEx to run_dcf_valuation, which discounted it at WACC. CFO can already include interest. For CFO of 80, CapEx of 20, and 10 of operating interest at a 20% tax rate, the old baseline was 60 while reconciled FCFF is 68. If interest was paid outside operations, adding 8 would overstate FCFF. The provider fields used by v1.0 do not establish the classification. Sensitivity used five explicit years instead of ten and Monte Carlo used a 150 bp floor instead of 100 bp.


- Reconciled FCFF and required explicit debt, cash and share inputs. DCF sensitivity now uses ten forecast years. Dividend scenarios use five explicit dividends. Workbook history consistently uses billions, including small amounts.
- Completed email-code recovery with an isolated Supabase client. Cleared account-specific batch and purge state when authentication ends.
- Moved audit insertion after completed report generation. Download and slider reruns preserve the valuation. Invalid basket symbols are isolated from valid peers.
- Reclassified audit errors and missing control rows. Historical 7/7 results cannot certify current RLS. Live recovery, controlled cross-account API reads and hosted patch behavior remain unverified.
- Pinned the ten direct runtime packages at the installed versions in `requirements.txt`. The runtime constraints record the 69 resolved transitive packages. The test manifest adds pytest 9.2.0. Both Python 3.12.13 environments passed 83 tests and pip dependency checks.

## v1.0

Released at `a4c4a6b` with 48 offline tests. The annotated tag and production release history are preserved.
