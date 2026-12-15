# Real-Data Software Hiring + SaaS Revenue Research

**Twelve actual companies. Yahoo adjusted prices. SEC-reported fundamentals. Indeed hiring observations. No generated data or fallback.**

This repository connects three projects: a four-signal equity study, an aggregate-hiring forecasting study, and a monthly portfolio-accounting engine. Data runs through **August 2026**. The companion [factor-model repository](https://github.com/jessieyang22/factor-model) contains the same version of the shared implementation and emphasizes the equity-factor study. The data and code are mirrored so each repository runs independently.

> The previous FF5 + hiring-proxy result claims are withdrawn. Earlier versions generated company hiring/revenue observations. The companion factor model also generated a hiring proxy and mock returns. Its figures and notebook results have been replaced. Prior versions remain in Git history; they are not evidence of an empirical hiring premium.

## Open the work

| Project | Research and implementation |
| --- | --- |
| Equity factors | [Research report](reports/factor_research.md) · [PDF](reports/factor_research.pdf) · [Analysis code](real_research/analyze.py) |
| Hiring and revenue forecasts | [Research report](reports/hiring_research.md) · [PDF](reports/hiring_research.pdf) · [Actual forecast scores](reports/forecast_scores.csv) |
| Backtesting framework | [Engine guide](docs/ENGINE.md) · [Engine code](real_research/engine.py) · [Tests using observed data](tests/test_real_research.py) |
| **Version 2: firm-level postings** | [Research report](reports/firm/firm_research.md) · [PDF](reports/firm/firm_research.pdf) · [Methodology](docs/FIRM_METHODOLOGY.md) · [Code](firm_research/) · [Tests](tests/test_firm_research.py) |

![Observed equity portfolio results](reports/equity_curves.png)

## What is actually being tested

**Equities:** ADBE, CRM, NOW, HUBS, DDOG, SNOW, WDAY, VEEV, CRWD, NET, MDB and ZS. Four fixed signals: 12-to-1-month price momentum, low volatility, SEC-reported operating margin and year-over-year revenue growth. Cross-sectional winsorization and standardization, equal composite weights, monthly tercile portfolios. No value signal is claimed because historical valuation inputs were not constructed.

**Hiring:** Indeed's **U.S. software-development job-postings index**, distributed through FRED. It is an occupation-wide series, not firm-level job postings. The test asks whether that hiring backdrop improves SaaS revenue forecasts beyond reported growth, margin, price momentum and company indicators. A separate SPY/cash rule tests aggregate hiring-based market timing.

**Framework:** Actual adjusted-price returns drive a self-financing cash-and-holdings ledger, monthly weight drift, transaction costs, borrowing costs and exposure/performance diagnostics. The same engine evaluates all portfolios.

## Results, without hiding the weak ones

The chronological test is January 2023-August 2026. These are retrospective historical calculations after modeled costs, not a live track record.

| Portfolio | Annualized return | Sharpe, zero hurdle | Maximum drawdown |
| --- | ---: | ---: | ---: |
| Composite long/short | -6.38% | -0.34 | -31.21% |
| Composite long-only | 23.07% | 0.74 | -40.17% |
| Eligible SaaS equal-weight | 29.92% | 0.89 | -38.47% |
| SPY buy-and-hold | 22.39% | 1.68 | -8.33% |

The long-only composite **underperforms the eligible-universe equal-weight comparison**. This run does not support claiming a composite stock-selection advantage.

Across 165 scored company/quarter forecasts in the test window, baseline RMSE is 0.1057 versus 0.0851 with aggregate hiring features (revenue growth in decimal units). This is descriptive improvement in a small, revised-vintage sample. The common hiring input means 165 company rows are not 165 independent macro observations.

## Version 2: firm-level postings

> Forecasting a company's revenue and forecasting its stock price are completely different problems. Hiring data seems to tell you something real about how fast software companies are growing, but the market is watching the same job postings everyone else is, so most of that information is already in prices by the time the data comes out. The next version I want to build would use job postings for each specific company instead of the whole industry. That would let me compare companies against each other, which the industry-wide index can't do.

Version 2 counts the open postings on each company's own job board (Greenhouse, Lever or Ashby), using Wayback Machine captures for history. That makes it possible to rank companies against each other each month and test that in a beta-hedged long/short. All portfolio accounting uses v1's engine unchanged.

**Data.** There are 905 company-month counts for **22 companies**: AMPL, APPN, ASAN, BOX, BRZE, CXM, DDOG, DOCN, DUOL, DV, GTLB, IOT, MQ, PD, PLTR, SNOW, TEAM, TENB, TTD, TWLO, YEXT and ZS. They run from Feb 2017 to Nov 2026, with coverage dense from mid-2020. Of 93 candidates, 71 were dropped. Most of these had no archived Greenhouse, Lever or Ashby board (typical of Workday or in-house career sites), or Wayback captured the board in fewer than 12 months. Five had boards but no usable Yahoo price history. Yahoo no longer serves CFLT, CWAN or OLO (delisted or renamed; survivorship), and its DOMO and WEAV histories start in July 2026. Three more had boards archived mostly before their listing dates (NET, KVYO, AI). Every candidate, the tokens tried and the reason are in [universe_log.csv](data/firm/universe_log.csv). Each count is the capture closest to and **before** the month-end close (within 31 days), with its Wayback URL, timestamp and SHA-256 stored in [postings.csv](data/firm/postings.csv).

| Analysis | Result |
| --- | --- |
| 1. Revenue forecasts | **Not testable in this build.** SEC rejects automated requests without a contact e-mail. Without one, labels exist only for DDOG, SNOW and ZS (v1's file), too few to train the ridge models. An indicative pooled regression on those 3 companies (n = 16) has the same sign as v1: +5.6 to +7.8 pp of next-quarter growth per s.d. of posting growth, t 2.3 to 3.3. It is far too small to rely on. |
| 2. Rank IC vs returns | 3-month posting growth vs next 1/3/6-month returns: **-0.063 (t -0.99, 40 months), -0.006 (t -0.17, 13 independent), +0.023 (t 0.57, 6 independent)**. The beta-residual 1-month ICs are negative (t -2.2 for the headline, 5 of 6 signals below -2). That does not hold at 3 or 6 months, and 36 IC tests were run. |
| 3. Beta-hedged long/short | IGV beta-matched: **-6.5% a year net (-5.4% gross), Sharpe -0.42, max drawdown -24.7%, realized IGV beta 0.02, SPY beta 0.15, correlation with SPY 0.14, turnover 8.6x**. Unhedged dollar-neutral: -8.2%, Sharpe -0.55, max drawdown -26.0%, IGV beta 0.00, correlation with SPY 0.11. The book trades in only 24 months (Oct 2023 to Nov 2026): it needs 9 names with posting growth and a 24-month beta, and the rest are cash months. At 50 bps a trade, the hedged return is -9.6%. |
| 4. Put spreads (modeled) | High-volatility shorts were replaced with 1-month 100/80 put spreads, priced with Black-Scholes using realized volatility. **The worst single short position goes from -40.3% (stock) to -8.1% (spread)**, and the worst month for that sleeve from -32.9% to -8.1%. The cost: -2.0% a month on average vs -0.65% for the stock shorts. The whole book returns -8.4% a year (worst month -8.7%), vs -6.5% with stock shorts (worst month -12.8%). |
| 5. Already in prices? | The posting-growth coefficient in monthly Fama-MacBeth regressions stays near zero: t -0.40 with no controls, -0.98 with momentum, -0.63 with momentum and past 3-month return. Posting growth tracks the **past** 3-month return (rank corr +0.10, t 1.8) and not the next one (-0.01, t -0.17). The revenue-growth control could not be run (no SEC labels, see 1). |

**What this says about Jessie's note.** At the firm level, posting growth did not predict relative returns in this sample, before or after hedging. Postings move with or after prices, which matches "already in prices." The other half of the note, that hiring tells you something real about growth, could not be tested at the firm level here. v1 supports it only at the industry level. Hedging to IGV did what it was built to do (realized beta near zero), but there was no hiring spread to isolate.

**Limits.** These limits matter more than the point estimates:
- **Survivorship.** Only companies still listed in Dec 2026, with a board Wayback archived. Archive density favors well-known names.
- **Wayback gaps.** Captures are irregular. Missing months stay missing, and growth needs both ends of the window.
- **ATS migrations.** Boards move (Greenhouse to Workday, a new token, the paginated job-boards.greenhouse.io). Growth is never computed across two boards, but a half-migrated board can still show a false drop. On paginated boards, the total comes from the page's own count and the R&D/sales split is left missing.
- **Small sample.** There are 22 names, a median of 11 a month, and 24 traded months. 3- and 6-month results have 13 and 6 independent months. None of this is a reserved out-of-sample test.
- **Function split.** R&D vs go-to-market is a keyword rule, not company headcount data.
- **Options.** Option prices are modeled, not observed. Realized volatility understates implied volatility, so the spreads here are probably too cheap.

**Prospective test.** `python -m firm_research.collect` saves each company's live board, dated and hashed, to [data/firm/forward/](data/firm/forward/). The first run was 2026-12-14: 45 companies, including names Wayback missed, such as OKTA, NET, MDB, ESTC, HUBS and VEEV. Running it every month-end starts a vintage-correct test that does not depend on Wayback.

```bash
python -m unittest discover -s tests -v          # v1 + v2 tests
python -m firm_research.analyze                  # rebuild v2 report from committed data
python -m firm_research.collect                  # add today's live boards (forward test)
SEC_USER_AGENT="Your Name you@example.com" python -m firm_research.download --stage finalize   # SEC labels for all 22, then re-run analyze
python -m firm_research.download --stage all     # full Wayback refresh (slow: ~1 request / 7 s by design)
```

## Run it

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m real_research.analyze
```

Committed, normalized **real observations** allow an offline run after installing dependencies. To refresh the underlying public sources:

```bash
python -m real_research.download --refresh
python -m real_research.analyze
```

The downloader raises errors if a source fails. It never switches to generated data. Refreshing current-vintage sources may change results; the fixed August 2026 cutoff does not freeze provider revisions.

## Sources and audit

- [Yahoo Finance](https://finance.yahoo.com/): adjusted monthly prices from the chart endpoint, starting January 2015 or IPO. Endpoints and original response hashes are in [manifest.json](data/real/manifest.json).
- [SEC EDGAR Company Facts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces): reported quarterly revenue and operating income. [Fundamental rows](data/real/fundamentals.csv) retain filing accessions, revenue tags and Q4 derivation flags.
- [Indeed via FRED: IHLIDXUSTPSOFTDEVE](https://fred.stlouisfed.org/series/IHLIDXUSTPSOFTDEVE): software-development job postings. Attribution: Indeed, retrieved via FRED, Federal Reserve Bank of St. Louis. [Indeed methodology and CC BY 4.0 license](https://github.com/hiring-lab/job_postings_tracker).

[Audit output](reports/audit.json) records input hashes, source retrieval timestamp, coverage and execution assumptions. No API keys are required. Full raw responses stay in the ignored `data/real/raw/` directory; normalized observations are committed for reproducibility.

## Limits that change the interpretation

1. This is a selected **surviving-company SaaS sample**, not historical S&P 500 membership. It excludes failed/acquired firms and has concentrated technology exposure.
2. Indeed revises its historical series. A one-month feature lag does **not** reconstruct historical availability. Treat the hiring analysis as retrospective, not vintage-correct out-of-sample evidence.
3. SEC quarters retain first reports. Q4 may be annual minus previously filed nine-month values, which can mix accounting vintages. Those derivations and accessions are visible for review.
4. Yahoo's current adjusted prices approximate total returns; there is no complete delisting panel, corporate-action ledger, stock-loan inventory or volume-based market-impact model.
5. Costs are 10 bps per dollar traded plus 100 bps annual short borrowing. Cash earns zero. Test splits are chronological but retrospectively chosen; no prospective alpha claim or multiple-testing-adjusted significance claim is made.

See [methodology](docs/METHODOLOGY.md), [validation](docs/VALIDATION.md), and the reports before using the numbers in a pitch or resume. Built with AI assistance; the source and limitations are exposed for independent review.
