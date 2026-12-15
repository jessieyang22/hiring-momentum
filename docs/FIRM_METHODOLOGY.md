# Version 2: firm-level postings methodology

Version 1 used one industry-wide series (Indeed software-development postings), so it could only say when the whole software sector was hiring. Version 2 counts open postings on each company's own job board. Then companies can be ranked against each other.

## Where the history comes from

Public companies that recruit through **Greenhouse, Lever or Ashby** publish one page that lists every open posting. The Wayback Machine has archived many of these pages over the years. For each company we:

1. **Guess the board token** (for example `boards.greenhouse.io/datadog`). The list is in `firm_research/universe.py`. Usually more than one token or ATS is tried.
2. **Find archived captures** with exact-URL lookups on the Wayback CDX API (`web.archive.org/cdx/search/cdx`). This runs in two phases. First, every candidate token gets one lookup on its hosted board page. Then all whole-board forms (embed page, jobs/departments APIs, job-boards.greenhouse.io, the Lever and Ashby APIs) are looked up for tokens that showed at least 6 months of captures, or that are live today in the forward collector. That came to 545 lookups in this build. CDX canonicalizes scheme, port, `www` and the trailing slash. Prefix scans are avoided because they walk every archived job page, and the first attempts with them timed out and triggered the Archive's connection-level rate block. Requests are spaced at least 7 seconds apart, with back-off on 429/503. The downloader raises if the Archive keeps refusing.
3. **Accept only whole-board forms.** Single job pages and filtered views (`?team=...`) are rejected. The regexes are in `listing_regexes`, and the tests cover them.
4. **Choose one capture per month-end:** the newest capture taken in the 31 days before 20:00 UTC on the month-end date (the US close). A capture from after the trade date is never used. If it fails to parse, up to two older captures in the same window are tried.
5. **Parse the capture** (`firm_research/parse.py`). There is one parser each for Greenhouse HTML, Greenhouse jobs JSON, Greenhouse departments JSON, the paginated `job-boards.greenhouse.io` (accepted only when the whole board fits on page 1), Lever HTML, the Lever API, the Ashby `__appData` and the Ashby API. A page that is not a listing returns *missing*, never zero.
6. **Verify identity.** A board counts only if at least half of its parsed captures mention the company's name or domain (`IDENTITY`). Generic tokens such as `box`, `toast` and `zoom` must match a domain or legal name, not the bare word.
7. **Apply validity rules.** A board showing fewer than 5 postings is treated as broken, not as a freeze. A company is kept with at least 12 valid months and at least 6 three-month growth pairs on one board, plus Yahoo prices for those months.

Every kept row in `data/firm/postings.csv` stores the Wayback timestamp, the playback URL (`id_` = original bytes), the original ATS URL and the SHA-256 of the archived body. Raw bodies are cached in the gitignored `data/firm/raw/`. `data/firm/universe_log.csv` records every candidate, the tokens tried and why it was kept or dropped.

## Counting

- **total**: unique posting ids on the board.
- **rd** (engineering, R&D, product, data, security, design) and **gtm** (sales, marketing, customer success, partners, solutions/sales engineering): a fixed keyword rule on title and department. Go-to-market words in the title win first, so a "Sales Engineer" counts as go-to-market. The remainder is **other**.
- **Growth**: `log(count_t / count_{t-h})` for h = 3 and 6 months, computed only when both ends come from the **same board**. Function growth uses `log((x_t+1)/(x_{t-h}+1))`. Nothing is interpolated across gaps or ATS migrations.

## Prices, labels, timing

- Monthly adjusted closes come from the Yahoo chart endpoint (as in v1), for the companies plus **IGV, QQQ and SPY**.
- Revenue labels are SEC first-report quarters, built by v1's `company_quarters` with the same availability rule (filing date + 1 day, strictly before the decision date). SEC now refuses automated clients that have no contact address in the User-Agent. Set `SEC_USER_AGENT="Your Name you@example.com"` to fetch labels for every company. Without it, the build reuses v1's committed SEC file for the overlapping names only, and the report says so.
- Beta is a trailing 36-month OLS beta (minimum 24) of monthly returns on IGV (QQQ as a check), Blume-adjusted (0.67 × raw + 0.33) and bounded to 0.25-3. It uses data through the decision month only.

## Portfolio

- Each month with at least 9 names: long the top tercile by 3-month total posting growth and short the bottom tercile, equal weight within each side. The signal was fixed in advance. Other signals are reported as ICs only.
- **Hedged version:** book sizes `a + b = 1` with `a × β_long = b × β_short`, so beta-adjusted dollars match. **Unhedged version:** +0.5 / -0.5.
- Accounting, costs and borrow come from `real_research/engine.py` unchanged: 10 bps per dollar traded, 100 bps a year borrow, zero cash rate.

## Put-spread overlay (modeled)

There is no free historical options data. Each flagged short is replaced by a one-month 100%/80% put spread priced with Black-Scholes (r = 0). Trailing 12-month realized volatility is the IV input, with 1.25× realized as a check, and the premium is marked up 10%. Payoffs use the observed next-month price change. A short is "squeeze-prone" when its 12-month realized volatility is in the top third of that month's names. This is a proxy: short-interest, float and market-cap history are not free. Two sizings are run. Notional-matched replaces each $1 of stock short with spreads on $1 of notional. Delta-matched buys enough spreads to equal the stock's delta at inception, capped at 3× notional.

## Forward collector

`python -m firm_research.collect` pulls the live board API for every mapped company and writes `data/firm/forward/<date>.csv`, with hashes in `data/firm/forward/manifest.json`. Run monthly, it builds a vintage-correct record for a prospective test that does not depend on Wayback.
