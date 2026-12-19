# v1.0.1 — unreleased

Review of v1.0 (a4c4a6b): data_fetcher.clean_financials passed reported FCF or CFO less CapEx to run_dcf_valuation, which discounted it at WACC. CFO can already include interest. For CFO of 80, CapEx of 20, and 10 of operating interest at a 20% tax rate, the old baseline was 60 while reconciled FCFF is 68. If interest was paid outside operations, adding 8 would overstate FCFF. The provider fields used by v1.0 do not establish the classification. Sensitivity used five explicit years instead of ten and Monte Carlo used a 150 bp floor instead of 100 bp.
