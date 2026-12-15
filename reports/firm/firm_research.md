# Firm-Level Hiring and SaaS Stocks

REAL OBSERVATIONS ONLY. Retrospective research; see limitations.

## 01 / Question and answer in brief

Jessie's note after v1: forecasting a company's revenue and forecasting its stock are different problems. Industry hiring seemed to say something real about software growth, but the market watches the same postings, so most of that is in prices by the time the data is out. Version 2 replaces the industry-wide Indeed index with job postings for each company, so companies can be ranked against each other.

Data: 905 company-month counts of open postings from archived applicant-tracking-system boards (Greenhouse, Lever, Ashby) for 22 public software companies, 2017-02-28 to 2026-11-30. 22 companies have at least one 3-month growth observation. 9 or more companies have posting growth in 40 months (median 11 names). The portfolio also needs a 24-month beta per name, which recent IPOs lack, so it first trades on 2023-09-30 and trades in 24 months.

Revenue: see section 04. Prices: the 3-month posting-growth rank IC with next-month returns averages -0.063 (HAC t -0.99, 40 months), which is indistinguishable from zero (|t| below 1).

Beta-hedged long/short (IGV beta-matched books): -6.5% a year net, Sharpe -0.42, max drawdown -24.7%, realized IGV beta 0.02. The unhedged dollar-neutral version: -8.2%, Sharpe -0.55, IGV beta 0.00. Both trade in only 24 months.

Put spreads (modeled with Black-Scholes, not market prices) cap the worst short-side losses at the premium, but they cost more on average and make the total result worse (section 08).

Bottom line: at the firm level, posting growth did not predict relative stock returns in this sample. Postings move with or after prices, which is what Jessie expected. Firm-level revenue forecasting needs SEC labels for the whole universe, and the next step is the forward-collected sample.

## 02 / Firm-level postings data

History comes from Wayback Machine captures of each company's public job board. For every month-end the newest capture taken in the 31 days before the 4pm ET close (20:00 UTC) is used, so a count is never taken from after the trade date. Its timestamp, the Wayback URL and a SHA-256 of the archived body are stored for every row in data/firm/postings.csv.

Accepted URL forms list the whole board: the Greenhouse hosted board and embed page, the Greenhouse jobs/departments APIs, the Lever hosted page and postings API, and the Ashby hosted page and posting API. Single-job pages and filtered views (?team=...) are rejected. Pages that do not parse to a listing are missing, not zero. A board with fewer than 5 postings is treated as broken (a migrated or emptied board), not as a hiring freeze.

Capture forms used: gh_html 434, gh_job_boards 223, gh_api_departments 105, lever_html 73, gh_api_jobs 26, gh_embed 19, ashby_html 16, lever_api 9. Companies by ATS: greenhouse 19, lever 3.

Identity: a mapping counts only when at least half of that board's parsed captures mention the company name or domain. Mappings were guessed, then checked against the archived page itself; data/firm/universe_log.csv lists every candidate, the tokens tried and the reason it was kept or dropped.

Function split: each posting is labelled R&D (engineering, product, data, security) or go-to-market (sales, marketing, customer success, partners) from its title and department with a fixed keyword rule; the rest is "other". This is a heuristic, not a company-reported headcount split.

Growth is the log change in open postings over 3 or 6 months, computed only when both ends come from the same board. If a company moved ATS or token, growth across the move is missing rather than stitched together.

![coverage](coverage.png)

![names_per_month](names_per_month.png)

## 03 / Universe and what was dropped

Candidates tried: 93 companies, 545 Wayback lookups across the v1 names and about 80 further public software companies. Kept: AMPL, APPN, ASAN, BOX, BRZE, CXM, DDOG, DOCN, DUOL, DV, GTLB, IOT, MQ, PD, PLTR, SNOW, TEAM, TENB, TTD, TWLO, YEXT, ZS.

Drops fall into three groups (reasons per company in data/firm/universe_log.csv). (1) No archived Greenhouse, Lever or Ashby board for any token tried. This is typical of companies whose careers sites run on Workday or their own systems; it covers most of the large caps, but the ATS they do use was not verified here. (2) A board exists but Wayback captured it in too few months, or it did not parse or show the company name. (3) The company was acquired or taken private, or its ticker was reassigned, and Yahoo no longer serves its price history. Group (3) is survivorship bias: only companies still listed in December 2026 remain.

## 04 / Analysis 1: does firm posting growth help revenue forecasts?

Design (v1 unchanged): ridge (penalty 1), company indicators, training scaled on training rows only. The label is the next reported quarter's year-over-year revenue growth from SEC first reports, used for training only after its filing date. Baseline: latest reported growth, operating margin, 12-1 month momentum. Augmented models add 3- and 6-month posting growth (total, then R&D and go-to-market). Every model is scored on identical company-quarters.

BLOCKED IN THIS BUILD: SEC now refuses automated requests whose User-Agent has no contact e-mail ("Undeclared Automated Tool"). No e-mail was added on Jessie's behalf, so labels come from v1's committed SEC file, which overlaps the postings universe in only 3 companies (DDOG, SNOW, ZS; 26 feature rows). The ridge models need at least 50 matured training rows over 8 quarters, so no forecast could be scored. This is not evidence for or against the revenue question. To run it: SEC_USER_AGENT="Name e-mail" python -m firm_research.download --stage finalize, then python -m firm_research.analyze.

Indicative only, from those few companies: a pooled regression of the revenue-growth change (next reported minus latest reported) on standardized posting growth, controlling for latest growth. g3_total: 5.6 pp of growth per s.d. (HAC t 2.33, n 16); g6_total: 7.8 pp of growth per s.d. (HAC t 3.04, n 16); g6_rd: 7.5 pp of growth per s.d. (HAC t 2.69, n 16); g6_gtm: 7.1 pp of growth per s.d. (HAC t 3.32, n 16). The sign agrees with v1 (more hiring, faster subsequent growth), but n = 16 rows from 3 companies cannot carry a conclusion.

| signal | coefficient | t | n |
| --- | --- | --- | --- |
| g3_total | 0.0565 | 2.3258 | 16 |
| g6_total | 0.0784 | 3.0376 | 16 |
| g6_rd | 0.0754 | 2.6925 | 16 |
| g6_gtm | 0.0710 | 3.3208 | 16 |

## 05 / Analysis 2: posting growth vs subsequent returns

Each month, companies are ranked by posting growth and by their return over the next 1, 3 and 6 months (Spearman rank IC). The IC series is averaged and its t-statistic uses Newey-West errors (lags = max(3, horizon)) because 3- and 6-month windows overlap. "Independent months" = months / horizon, the honest count of non-overlapping observations.

The beta-residual IC subtracts each stock's trailing IGV beta times the IGV return first, so it ranks stock-specific moves only.

Headline (3-month total growth): 1-month IC -0.063 (t -0.99, 40 months); 3-month IC -0.006 (t -0.17, 13 independent); 6-month IC 0.023 (t 0.57, 6 independent). Six signals x three horizons is 18 tests; at that count one |t| above 2 is expected by chance.

![ic_by_horizon](ic_by_horizon.png)

| signal | horizon_months | months | independent_months | mean_rank_ic | hac_t | hac_t_beta_residual |
| --- | --- | --- | --- | --- | --- | --- |
| g3_total | 1 | 40 | 40 | -0.063 | -0.994 | -2.219 |
| g6_total | 1 | 37 | 37 | -0.057 | -1.052 | -2.324 |
| g3_rd | 1 | 25 | 25 | -0.095 | -1.004 | -4.537 |
| g3_gtm | 1 | 25 | 25 | -0.083 | -1.362 | -5.413 |
| g6_rd | 1 | 19 | 19 | -0.016 | -0.176 | 0.004 |
| g6_gtm | 1 | 19 | 19 | -0.029 | -0.293 | -2.967 |
| g3_total | 3 | 40 | 13 | -0.006 | -0.167 | -0.577 |
| g6_total | 3 | 37 | 12 | 0.067 | 1.584 | 2.286 |
| g3_rd | 3 | 25 | 8 | -0.009 | -0.116 | 0.571 |
| g3_gtm | 3 | 25 | 8 | -0.092 | -1.725 | -1.958 |
| g6_rd | 3 | 19 | 6 | 0.006 | 0.067 | 0.067 |
| g6_gtm | 3 | 19 | 6 | -0.012 | -0.187 | -0.614 |
| g3_total | 6 | 39 | 6 | 0.023 | 0.566 | 0.609 |
| g6_total | 6 | 37 | 6 | 0.029 | 0.475 | 1.072 |
| g3_rd | 6 | 25 | 4 | 0.004 | 0.048 | -0.982 |
| g3_gtm | 6 | 25 | 4 | -0.102 | -3.128 | -1.135 |
| g6_rd | 6 | 19 | 3 | 0.030 | 0.596 | -1.290 |
| g6_gtm | 6 | 19 | 3 | -0.084 | -1.835 | -2.913 |

## 06 / Analysis 3: beta-hedged long/short

Each month with 9+ names: long the top third by 3-month posting growth, short the bottom third, equal weight within each side. Hedged version: the long and short books are scaled so beta-adjusted dollars match (long book x average long beta = short book x average short beta, gross 100%). Beta is the trailing 36-month monthly beta to IGV (minimum 24 months), Blume-adjusted toward 1 and bounded 0.25-3, from the same Yahoo source as v1.

Why IGV: the aim is a result that reflects relative hiring, not the software sector. IGV is the software-sector ETF, so matching IGV beta removes both the market and the software factor these names share. QQQ is run as a check; it hedges the market but leaves more software-specific exposure.

Costs and accounting are v1's engine unchanged: 10 bps per dollar traded, 100 bps a year short borrow, zero cash rate, self-financing ledger.

Hedged (IGV): -6.5% net a year (-5.4% before costs), Sharpe -0.42, max drawdown -24.7%, realized beta to IGV 0.02 / QQQ 0.06 / SPY 0.15, correlation with SPY 0.14, turnover 8.6x a year.

Unhedged dollar-neutral: -8.2% net, Sharpe -0.55, max drawdown -26.0%, beta to IGV 0.00, correlation with SPY 0.11. QQQ-hedged: -7.0%, Sharpe -0.46, IGV beta 0.02.

Sample: the book trades in 24 of the 39 months from its first trade (a month needs 9 names with posting growth AND a 24-month beta); in the other months it holds cash, and those zero months are in the statistics. Hedged vs unhedged: both end with near-zero realized IGV beta because the top and bottom terciles carry similar average betas (book sizes stay near 50/50). Matching beta dollars changed realized IGV beta from 0.00 to 0.02 and annual return from -8.2% to -6.5%; both are losses, and the difference is within noise for 24 traded months.

After-the-fact sensitivity with v1's 6-name minimum (41 traded months): hedged -8.9% a year, Sharpe -0.57, max drawdown -47.5%. Not the headline, because the 9-name rule was set first.

![equity_curves](equity_curves.png)

| strategy | sample | annualized_return | sharpe | max_drawdown | beta_igv | corr_spy |
| --- | --- | --- | --- | --- | --- | --- |
| hedged_beta_igv | full | -6.5% | -0.424 | -24.7% | 0.025 | 0.138 |
| unhedged_dollar_neutral | full | -8.2% | -0.551 | -26.0% | 0.002 | 0.107 |
| hedged_beta_qqq | full | -7.0% | -0.463 | -25.3% | 0.023 | 0.130 |
| hedged_beta_igv | full, 6-name minimum (post-hoc) | -8.9% | -0.568 | -47.5% | 0.017 | 0.135 |
| unhedged_dollar_neutral | full, 6-name minimum (post-hoc) | -11.3% | -0.742 | -52.4% | -0.050 | 0.079 |

## 07 / Cost sensitivity

Same hedged targets rerun at 0-50 bps per dollar traded (borrow held at 100 bps a year).

| one_way_bps | annualized_return | annualized_gross_return | sharpe | max_drawdown |
| --- | --- | --- | --- | --- |
| 0 | -5.7% | -5.4% | -0.361 | -23.0% |
| 5 | -6.1% | -5.4% | -0.392 | -23.9% |
| 10 | -6.5% | -5.4% | -0.424 | -24.7% |
| 25 | -7.7% | -5.4% | -0.518 | -27.3% |
| 50 | -9.6% | -5.4% | -0.675 | -31.3% |

## 08 / Analysis 4: put spreads instead of squeeze-prone shorts (MODELED)

APPROXIMATION. There is no free historical option-price data, so option prices are modeled: Black-Scholes, zero rate, one-month expiry, long the at-the-money put and short the 80% put, with trailing 12-month realized volatility as the implied-volatility input (and 1.25x realized as a check, since implied usually exceeds realized). Premium is marked up 10% for bid-ask. Payoffs use the observed next-month price change. These are not traded option prices.

Squeeze-prone proxy: a short whose trailing 12-month realized volatility is in the top third of that month's names. Historical short interest, float and market cap are not available free, so volatility stands in for "small or squeeze-prone".

Per $1 of short notional on flagged names, the worst single stock-short position-month lost 40.3% on one position; the put spread's worst was 8.1% (the premium). Worst flagged-sleeve month: stock -32.9% vs put spread -8.1%. Average flagged position: stock -0.65% vs put spread -2.03% a month.

Portfolio with flagged shorts replaced (same notional): -8.4% a year, Sharpe -0.64, max drawdown -27.8%, worst month -8.7%, IGV beta 0.09, versus the stock-short hedged book's worst month -12.8%. Notional-matched spreads carry much less short delta than the stock, so this version is not beta-neutral; the delta-matched row buys enough spreads to match the stock's delta at inception.

![short_side_tail](short_side_tail.png)

| scope | iv_multiplier | instrument | worst_position | p5_position | mean_position | worst_sleeve_month |
| --- | --- | --- | --- | --- | --- | --- |
| all | 1.000 | stock short | -40.3% | -25.9% | -1.7% | -21.9% |
| all | 1.000 | put spread | -8.1% | -7.3% | -1.9% | -6.7% |
| all | 1.250 | stock short | -40.3% | -25.9% | -1.7% | -21.9% |
| all | 1.250 | put spread | -9.0% | -8.3% | -2.8% | -7.7% |
| squeeze | 1.000 | stock short | -40.3% | -26.6% | -0.7% | -32.9% |
| squeeze | 1.000 | put spread | -8.1% | -7.6% | -2.0% | -8.1% |
| squeeze | 1.250 | stock short | -40.3% | -26.6% | -0.7% | -32.9% |
| squeeze | 1.250 | put spread | -9.0% | -8.6% | -3.0% | -9.0% |

| strategy | annualized_return | sharpe | max_drawdown | worst_month | beta_igv |
| --- | --- | --- | --- | --- | --- |
| overlay_squeeze_notional_iv1 | -8.4% | -0.642 | -27.8% | -8.7% | 0.085 |
| overlay_squeeze_notional_iv1.25 | -9.8% | -0.757 | -30.9% | -8.8% | 0.087 |
| overlay_squeeze_delta_iv1 | -13.1% | -0.875 | -36.7% | -9.1% | 0.052 |
| overlay_squeeze_delta_iv1.25 | -17.5% | -1.146 | -46.4% | -10.4% | 0.054 |
| overlay_all_notional_iv1 | -7.2% | -0.545 | -25.9% | -6.9% | 0.141 |
| overlay_all_notional_iv1.25 | -10.5% | -0.823 | -33.6% | -7.3% | 0.140 |
| overlay_all_delta_iv1 | -16.6% | -1.071 | -44.6% | -9.1% | 0.085 |
| overlay_all_delta_iv1.25 | -25.9% | -1.615 | -62.2% | -11.0% | 0.077 |
| stock_shorts_hedged_beta_igv | -6.5% | -0.424 | -24.7% | -12.8% | 0.025 |

## 09 / Analysis 5: is the hiring information already in prices?

Fama-MacBeth: every month, regress next-month (and next-3-month) returns across companies on standardized posting growth alone, then adding what was already known: latest reported revenue growth and 12-1 month price momentum. Coefficients are averaged over months with Newey-West t-statistics.

Posting-growth coefficient on next-month return (return per 1 s.d. of posting growth): no controls: -0.29% (t -0.40, 40 months); momentum_z: -0.72% (t -0.98, 33 months); ret3_z: -0.17% (t -0.24, 40 months); momentum_z+ret3_z: -0.44% (t -0.63, 33 months).

The revenue-growth control could not be run: it needs SEC labels for 9+ companies in a month, and this build has them for 3 (see section 04). The past-3-month-return control (ret3) was added after seeing the timing check below, so it is exploratory.

Timing check: posting growth vs the PAST 3-month return has mean rank correlation 0.105 (t 1.81); vs the NEXT 3-month return -0.006 (t -0.17). If prices move with or before postings, the market already has the information when the board changes.

Verdict on the hypothesis: no positive posting-growth signal shows up in later returns. The raw rank ICs for the headline signal are -0.063, -0.006 and 0.023 at 1, 3 and 6 months (all |t| below 2), and the Fama-MacBeth coefficient stays near zero with every control that could be run. If anything, the sign is negative: 5 of 6 signals have beta-residual 1-month ICs below t = -2 (g3_total, g6_total, g3_rd, g3_gtm, g6_gtm), with mean ICs from -0.11 to -0.33. Faster-hiring names lagged the next month after removing IGV beta (computed on the names that have a 24-month beta). That does not hold at 3 or 6 months or in the raw IC, and 36 IC tests were run, so treat it as noise or short-term reversal, not as a short signal. Raw IC t-stats below -2: g3_gtm 6m. Posting growth lines up more with returns that already happened (rank corr t 1.81) than with returns to come (t -0.17). That pattern matches Jessie's note: by the time a company's board changes, its stock has already moved. The revenue half of the note (hiring predicts growth) is untested at the firm level here for lack of SEC labels; v1 found it at the industry level.

| horizon_months | controls | term | mean_coefficient | hac_t | months |
| --- | --- | --- | --- | --- | --- |
| 1 | none | intercept | 0.0001 | 0.0106 | 40 |
| 1 | none | g3_total_z | -0.0029 | -0.3973 | 40 |
| 1 | growth_z | g3_total_z | n/a | n/a | 0 |
| 1 | momentum_z | intercept | 0.0091 | 0.9226 | 33 |
| 1 | momentum_z | g3_total_z | -0.0072 | -0.9766 | 33 |
| 1 | momentum_z | momentum_z | 0.0068 | 1.0864 | 33 |
| 1 | ret3_z | intercept | -0.0022 | -0.1786 | 40 |
| 1 | ret3_z | g3_total_z | -0.0017 | -0.2408 | 40 |
| 1 | ret3_z | ret3_z | -0.0030 | -0.5142 | 40 |
| 1 | momentum_z+ret3_z | intercept | 0.0080 | 0.7840 | 33 |
| 1 | momentum_z+ret3_z | g3_total_z | -0.0044 | -0.6286 | 33 |
| 1 | momentum_z+ret3_z | momentum_z | 0.0074 | 1.2023 | 33 |
| 1 | momentum_z+ret3_z | ret3_z | -0.0074 | -1.5001 | 33 |
| 1 | growth_z+momentum_z | g3_total_z | n/a | n/a | 0 |
| 3 | none | intercept | -0.0139 | -0.3934 | 40 |
| 3 | none | g3_total_z | -0.0024 | -0.2536 | 40 |
| 3 | growth_z | g3_total_z | n/a | n/a | 0 |
| 3 | momentum_z | intercept | 0.0232 | 0.7665 | 33 |
| 3 | momentum_z | g3_total_z | -0.0054 | -0.4609 | 33 |
| 3 | momentum_z | momentum_z | 0.0417 | 2.7237 | 33 |
| 3 | ret3_z | intercept | -0.0157 | -0.4410 | 40 |
| 3 | ret3_z | g3_total_z | -0.0026 | -0.2890 | 40 |
| 3 | ret3_z | ret3_z | 0.0118 | 1.2517 | 40 |
| 3 | momentum_z+ret3_z | intercept | 0.0233 | 0.7683 | 33 |
| 3 | momentum_z+ret3_z | g3_total_z | -0.0104 | -0.8723 | 33 |
| 3 | momentum_z+ret3_z | momentum_z | 0.0343 | 1.9500 | 33 |
| 3 | momentum_z+ret3_z | ret3_z | 0.0056 | 0.4656 | 33 |
| 3 | growth_z+momentum_z | g3_total_z | n/a | n/a | 0 |

| window | mean_rank_corr_with_g3_total | hac_t | months |
| --- | --- | --- | --- |
| past 3m return (t-3..t) | 0.105 | 1.812 | 40 |
| next 3m return (t..t+3) | -0.006 | -0.167 | 40 |

## 10 / Limitations

Survivorship: only companies still listed with Yahoo prices in December 2026 and whose boards Wayback archived. Acquired, private and failed companies are missing, and archive density itself favors larger, better-known companies.

Wayback gaps: captures are irregular. Months without a whole-board capture in the 31-day window are missing; growth needs both ends, so gaps remove signal months. Nothing is interpolated.

ATS migrations: when a company moves from Greenhouse to Workday or changes its board token, the old board shrinks or vanishes. Growth is never computed across boards, but a partly migrated board can still show a false drop before it disappears. Counts below 5 are excluded for this reason.

Open postings are not hires: evergreen requisitions, reposts and multi-location duplicates all add noise; some boards list internships or many locations per role.

Small sample: few companies per month and few independent months. Results are exploratory; the 2023+ subsample is not a reserved out-of-sample test because the design was chosen with full history available.

Options are modeled, not observed. Realized volatility understates implied volatility around earnings and squeezes, so modeled spreads are likely too cheap.

Prospective test: firm_research/collect.py stores today's live board for each company (data/firm/forward/). Run monthly, it builds a vintage-correct record that does not depend on what Wayback happened to capture.

