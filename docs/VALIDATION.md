# Validation record

Verified 2026-09-11 in the authoring runtime.

- 12 tests passed using the committed real observations.
- Full research pipeline completed with 9 portfolios, revenue forecasts, horizon regressions, risk diagnostics, charts and reports.
- Source CSV hashes are checked at load and again before completing an analysis.
- Tests cover actual-observation identity, filing availability, future-input perturbations, no same-row return, costs/cash reconciliation, missing-price failure, portfolio exposure and target/feature reproducibility.
- Company revenue targets match retained SEC observations; all training-label timestamps precede their forecast dates.

This does not verify an investable edge. Revised hiring history, survivor selection, mixed-vintage Q4 calculations and imperfect execution assumptions remain explicitly documented.

## Version 2 (firm-level postings), verified 2026-12-14

- `python -m unittest discover -s tests -v` runs 29 tests (12 v1 + 17 v2), all passing on the committed observations.
- v2 tests cover the parsers (classification, accepted URL forms, rejection of non-listings), snapshot timing (every capture is before 20:00 UTC on the month-end and within 31 days), observed-not-filled counts, growth never crossing two boards, future postings and prices not changing earlier signals or betas, beta-matched book sizes, the engine cash identity on the hedged book, the put-spread payoff bounds, matured revenue labels and the IC independent-month count.
- Normalized CSV hashes are checked on load (`data/firm/manifest.json`), as in v1.
- These tests do not show that any edge exists. The sample is 22 surviving companies, and only 24 months could be traded.
