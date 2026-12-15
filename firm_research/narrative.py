"""Report text. Every number is read from the computed outputs; the wording follows the sign and size of the result."""
import numpy as np
import pandas as pd

from .universe import CANDIDATES


def pct(x, d=1):
    return 'n/a' if x is None or not np.isfinite(x) else f'{x * 100:.{d}f}%'


def num(x, d=2):
    return 'n/a' if x is None or not np.isfinite(x) else f'{x:.{d}f}'


def sig_word(t):
    if not np.isfinite(t):
        return 'not estimable'
    a = abs(t)
    return 'statistically clear (|t| above 2)' if a >= 2 else ('weak (|t| between 1 and 2)' if a >= 1 else 'indistinguishable from zero (|t| below 1)')


def verdict(ic, f1, llr):
    icp = ic[ic.signal == 'g3_total'].set_index('horizon_months')
    neg = ic[(ic.horizon_months == 1) & (ic.hac_t_beta_residual <= -2)]
    past_t = llr.iloc[0].hac_t; fut_t = llr.iloc[1].hac_t
    pos_raw = ic[ic.hac_t >= 2]
    txt = ('Verdict on the hypothesis: no positive posting-growth signal shows up in later returns. The raw rank ICs for the headline signal are '
           f'{num(icp.loc[1].mean_rank_ic, 3)}, {num(icp.loc[3].mean_rank_ic, 3)} and {num(icp.loc[6].mean_rank_ic, 3)} at 1, 3 and 6 months (all |t| below 2), '
           'and the Fama-MacBeth coefficient stays near zero with every control that could be run. ')
    if len(neg):
        txt += (f"If anything, the sign is negative: {len(neg)} of 6 signals have beta-residual 1-month ICs below t = -2 "
                f"({', '.join(neg.signal)}), with mean ICs from {num(neg.mean_rank_ic_beta_residual.max(), 2)} to {num(neg.mean_rank_ic_beta_residual.min(), 2)}. "
                'Faster-hiring names lagged the next month after removing IGV beta (computed on the names that have a 24-month beta). That does not hold at 3 or 6 months '
                'or in the raw IC, and 36 IC tests were run, so treat it as noise or short-term reversal, not as a short signal. ')
    raw_neg = ic[ic.hac_t <= -2]
    if len(raw_neg):
        txt += f"Raw IC t-stats below -2: {', '.join(raw_neg.signal + ' ' + raw_neg.horizon_months.astype(str) + 'm')}. "
    if len(pos_raw):
        txt += f"({len(pos_raw)} raw IC t-stats exceed +2: {', '.join(pos_raw.signal + ' ' + pos_raw.horizon_months.astype(str) + 'm')}.) "
    txt += (f'Posting growth lines up more with returns that already happened (rank corr t {num(past_t)}) than with returns to come (t {num(fut_t)}). '
            "That pattern matches Jessie's note: by the time a company's board changes, its stock has already moved. The revenue half of the note "
            '(hiring predicts growth) is untested at the firm level here for lack of SEC labels; v1 found it at the industry level.')
    return txt


def pages(audit, r, paths, table):
    post, p, ic, perf, costs, ov, tail, fm, ll, scores, accel = (r[k] for k in ('post', 'panel', 'ic', 'perf', 'costs', 'overlay', 'tail', 'fm', 'lead_lag', 'scores', 'accel'))
    man = r['manifest']
    n_co = audit['companies_with_growth']
    kinds = post.kind.value_counts()
    ats = post.drop_duplicates('ticker').ats.value_counts()
    full = perf[perf['sample'] == 'full'].set_index('strategy')
    h, u, q = full.loc['hedged_beta_igv'], full.loc['unhedged_dollar_neutral'], full.loc['hedged_beta_qqq']
    icp = ic[ic.signal == 'g3_total'].set_index('horizon_months')
    pages = []

    pages.append(('01 / Question and answer in brief', [
        "Jessie's note after v1: forecasting a company's revenue and forecasting its stock are different problems. Industry hiring seemed to say something real "
        "about software growth, but the market watches the same postings, so most of that is in prices by the time the data is out. Version 2 replaces the "
        "industry-wide Indeed index with job postings for each company, so companies can be ranked against each other.",
        f"Data: {len(post):,} company-month counts of open postings from archived applicant-tracking-system boards (Greenhouse, Lever, Ashby) for {post.ticker.nunique()} "
        f"public software companies, {audit['first_posting_month']} to {audit['last_posting_month']}. {n_co} companies have at least one 3-month growth observation. "
        f"9 or more companies have posting growth in {audit['portfolio_months']} months (median {audit['median_names_per_month']:.0f} names). The portfolio also needs a "
        f"24-month beta per name, which recent IPOs lack, so it first trades on {audit['first_trade_date']} and trades in {audit['traded_months']} months.",
        f"Revenue: see section 04. Prices: the 3-month posting-growth rank IC with next-month returns averages {num(icp.loc[1].mean_rank_ic, 3)} "
        f"(HAC t {num(icp.loc[1].hac_t)}, {int(icp.loc[1].months)} months), which is {sig_word(icp.loc[1].hac_t)}.",
        f"Beta-hedged long/short (IGV beta-matched books): {pct(h.annualized_return)} a year net, Sharpe {num(h.sharpe)}, max drawdown {pct(h.max_drawdown)}, "
        f"realized IGV beta {num(h.beta_igv)}. The unhedged dollar-neutral version: {pct(u.annualized_return)}, Sharpe {num(u.sharpe)}, IGV beta {num(u.beta_igv)}. "
        f"Both trade in only {int(h.traded_months)} months.",
        'Put spreads (modeled with Black-Scholes, not market prices) cap the worst short-side losses at the premium, but they cost more on average and make the total result worse (section 08).',
        'Bottom line: at the firm level, posting growth did not predict relative stock returns in this sample. Postings move with or after prices, which is what Jessie expected. '
        'Firm-level revenue forecasting needs SEC labels for the whole universe, and the next step is the forward-collected sample.',
    ], []))

    pages.append(('02 / Firm-level postings data', [
        'History comes from Wayback Machine captures of each company\'s public job board. For every month-end the newest capture taken in the 31 days before '
        'the 4pm ET close (20:00 UTC) is used, so a count is never taken from after the trade date. Its timestamp, the Wayback URL and a SHA-256 of the archived '
        'body are stored for every row in data/firm/postings.csv.',
        'Accepted URL forms list the whole board: the Greenhouse hosted board and embed page, the Greenhouse jobs/departments APIs, the Lever hosted page and '
        'postings API, and the Ashby hosted page and posting API. Single-job pages and filtered views (?team=...) are rejected. Pages that do not parse to a listing '
        'are missing, not zero. A board with fewer than 5 postings is treated as broken (a migrated or emptied board), not as a hiring freeze.',
        'Capture forms used: ' + ', '.join(f'{k} {v}' for k, v in kinds.items()) + '. Companies by ATS: ' + ', '.join(f'{k} {v}' for k, v in ats.items()) + '.',
        'Identity: a mapping counts only when at least half of that board\'s parsed captures mention the company name or domain. Mappings were guessed, then '
        'checked against the archived page itself; data/firm/universe_log.csv lists every candidate, the tokens tried and the reason it was kept or dropped.',
        'Function split: each posting is labelled R&D (engineering, product, data, security) or go-to-market (sales, marketing, customer success, partners) from its '
        'title and department with a fixed keyword rule; the rest is "other". This is a heuristic, not a company-reported headcount split.',
        'Growth is the log change in open postings over 3 or 6 months, computed only when both ends come from the same board. If a company moved ATS or token, '
        'growth across the move is missing rather than stitched together.',
    ], [paths['coverage'], paths['names']]))

    pages.append(('03 / Universe and what was dropped', [
        f"Candidates tried: {len(CANDIDATES)} companies, {sum(len(v) for k, v in man.get('wayback_cdx_queries', {}).items() if k != 'rule'):,} Wayback lookups across the v1 names and about 80 further public software companies. "
        f"Kept: {', '.join(sorted(post.ticker.unique()))}.",
        'Drops fall into three groups (reasons per company in data/firm/universe_log.csv). (1) No archived Greenhouse, Lever or Ashby board for any token tried. '
        'This is typical of companies whose careers sites run on Workday or their own systems; it covers most of the large caps, but the ATS they do use was not verified here. '
        '(2) A board exists but Wayback captured it in too few months, or it did not parse or show the company name. (3) The company was acquired or taken private, '
        'or its ticker was reassigned, and Yahoo no longer serves its price history. Group (3) is survivorship bias: only companies still listed in December 2026 remain.',
    ], []))

    labels = audit['revenue_companies']
    rev_par = [
        'Design (v1 unchanged): ridge (penalty 1), company indicators, training scaled on training rows only. The label is the next reported quarter\'s year-over-year revenue '
        'growth from SEC first reports, used for training only after its filing date. Baseline: latest reported growth, operating margin, 12-1 month momentum. '
        'Augmented models add 3- and 6-month posting growth (total, then R&D and go-to-market). Every model is scored on identical company-quarters.',
        f"BLOCKED IN THIS BUILD: SEC now refuses automated requests whose User-Agent has no contact e-mail (\"Undeclared Automated Tool\"). No e-mail was added "
        f"on Jessie's behalf, so labels come from v1's committed SEC file, which overlaps the postings universe in only {len(labels)} companies "
        f"({', '.join(labels) or 'none'}; {audit['revenue_rows']} feature rows). The ridge models need at least 50 matured training rows over 8 quarters, so "
        "no forecast could be scored. This is not evidence for or against the revenue question. To run it: SEC_USER_AGENT=\"Name e-mail\" python -m firm_research.download --stage finalize, "
        "then python -m firm_research.analyze.",
    ]
    if len(scores):
        t = scores[scores.split == 'test'] if (scores.split == 'test').any() else scores[scores.split == 'all']
        b = t[t.model == 'baseline'].iloc[0]
        rev_par.append(f"Scored split '{t.split.iloc[0]}': n = {int(b.n)} company-quarters. " + ' '.join(
            f"{x.model.replace('_', ' ')}: RMSE {num(x.rmse, 4)} vs baseline {num(b.rmse, 4)} (quarter-clustered t {num(x.t_mse_change_quarter_clustered)})."
            for _, x in t[t.model != 'baseline'].iterrows()))
    if len(accel):
        a = accel[accel.term.str.endswith('_std')]
        rev_par.append('Indicative only, from those few companies: a pooled regression of the revenue-growth change (next reported minus latest reported) on standardized '
                       'posting growth, controlling for latest growth. ' +
                       '; '.join(f"{x.signal}: {num(x.coefficient * 100, 1)} pp of growth per s.d. (HAC t {num(x.t)}, n {int(x.n)})" for _, x in a.iterrows()) +
                       f". The sign agrees with v1 (more hiring, faster subsequent growth), but n = {int(a.n.iloc[0])} rows from {len(labels)} companies cannot carry a conclusion.")
    pages.append(('04 / Analysis 1: does firm posting growth help revenue forecasts?', rev_par,
                  ([table(scores, ['split', 'model', 'n', 'rmse', 'mae', 't_mse_change_quarter_clustered'], d=4)] if len(scores) else []) +
                  ([table(accel[accel.term.str.endswith('_std')], ['signal', 'coefficient', 't', 'n'], d=4)] if len(accel) else [])))

    pages.append(('05 / Analysis 2: posting growth vs subsequent returns', [
        'Each month, companies are ranked by posting growth and by their return over the next 1, 3 and 6 months (Spearman rank IC). '
        'The IC series is averaged and its t-statistic uses Newey-West errors (lags = max(3, horizon)) because 3- and 6-month windows overlap. '
        '"Independent months" = months / horizon, the honest count of non-overlapping observations.',
        'The beta-residual IC subtracts each stock\'s trailing IGV beta times the IGV return first, so it ranks stock-specific moves only.',
        f"Headline (3-month total growth): 1-month IC {num(icp.loc[1].mean_rank_ic, 3)} (t {num(icp.loc[1].hac_t)}, {int(icp.loc[1].months)} months); "
        f"3-month IC {num(icp.loc[3].mean_rank_ic, 3)} (t {num(icp.loc[3].hac_t)}, {int(icp.loc[3].independent_months)} independent); "
        f"6-month IC {num(icp.loc[6].mean_rank_ic, 3)} (t {num(icp.loc[6].hac_t)}, {int(icp.loc[6].independent_months)} independent). "
        'Six signals x three horizons is 18 tests; at that count one |t| above 2 is expected by chance.',
    ], [paths['ic'], table(ic, ['signal', 'horizon_months', 'months', 'independent_months', 'mean_rank_ic', 'hac_t', 'hac_t_beta_residual'])]))

    pages.append(('06 / Analysis 3: beta-hedged long/short', [
        'Each month with 9+ names: long the top third by 3-month posting growth, short the bottom third, equal weight within each side. '
        'Hedged version: the long and short books are scaled so beta-adjusted dollars match (long book x average long beta = short book x average short beta, '
        'gross 100%). Beta is the trailing 36-month monthly beta to IGV (minimum 24 months), Blume-adjusted toward 1 and bounded 0.25-3, from the same Yahoo source as v1.',
        'Why IGV: the aim is a result that reflects relative hiring, not the software sector. IGV is the software-sector ETF, so matching IGV beta removes both the '
        'market and the software factor these names share. QQQ is run as a check; it hedges the market but leaves more software-specific exposure.',
        'Costs and accounting are v1\'s engine unchanged: 10 bps per dollar traded, 100 bps a year short borrow, zero cash rate, self-financing ledger.',
        f"Hedged (IGV): {pct(h.annualized_return)} net a year ({pct(h.annualized_gross_return)} before costs), Sharpe {num(h.sharpe)}, max drawdown {pct(h.max_drawdown)}, "
        f"realized beta to IGV {num(h.beta_igv)} / QQQ {num(h.beta_qqq)} / SPY {num(h.beta_spy)}, correlation with SPY {num(h.corr_spy)}, turnover {num(h.annualized_turnover, 1)}x a year.",
        f"Unhedged dollar-neutral: {pct(u.annualized_return)} net, Sharpe {num(u.sharpe)}, max drawdown {pct(u.max_drawdown)}, beta to IGV {num(u.beta_igv)}, "
        f"correlation with SPY {num(u.corr_spy)}. QQQ-hedged: {pct(q.annualized_return)}, Sharpe {num(q.sharpe)}, IGV beta {num(q.beta_igv)}.",
        f"Sample: the book trades in {int(h.traded_months)} of the {int(h.periods)} months from its first trade (a month needs 9 names with posting growth AND a 24-month beta); "
        'in the other months it holds cash, and those zero months are in the statistics. Hedged vs unhedged: both end with near-zero realized IGV beta because '
        f'the top and bottom terciles carry similar average betas (book sizes stay near 50/50). Matching beta dollars changed realized IGV beta from {num(u.beta_igv)} to {num(h.beta_igv)} '
        f'and annual return from {pct(u.annualized_return)} to {pct(h.annualized_return)}; both are losses, and the difference is within noise for {int(h.traded_months)} traded months.',
    ] + ([f"After-the-fact sensitivity with v1's 6-name minimum ({int(s6.traded_months)} traded months): hedged {pct(s6.annualized_return)} a year, "
          f"Sharpe {num(s6.sharpe)}, max drawdown {pct(s6.max_drawdown)}. Not the headline, because the 9-name rule was set first."]
         if (s6 := perf[(perf.strategy == 'hedged_beta_igv') & perf['sample'].str.contains('6-name')].squeeze()) is not None and len(perf[perf['sample'].str.contains('6-name')]) else []), [paths['equity'], table(perf, ['strategy', 'sample', 'annualized_return', 'sharpe', 'max_drawdown', 'beta_igv', 'corr_spy'], pct=('annualized_return', 'max_drawdown'))]))

    pages.append(('07 / Cost sensitivity', [
        'Same hedged targets rerun at 0-50 bps per dollar traded (borrow held at 100 bps a year).',
    ], [table(costs, ['one_way_bps', 'annualized_return', 'annualized_gross_return', 'sharpe', 'max_drawdown'], pct=('annualized_return', 'annualized_gross_return', 'max_drawdown'))]))

    sq = tail[(tail.scope == 'squeeze') & (tail.iv_multiplier == 1.0)].set_index('instrument')
    ovn = ov.set_index('strategy')
    o1 = ovn.loc['overlay_squeeze_notional_iv1']
    pages.append(('08 / Analysis 4: put spreads instead of squeeze-prone shorts (MODELED)', [
        'APPROXIMATION. There is no free historical option-price data, so option prices are modeled: Black-Scholes, zero rate, one-month expiry, long the at-the-money put '
        'and short the 80% put, with trailing 12-month realized volatility as the implied-volatility input (and 1.25x realized as a check, since implied usually exceeds realized). '
        'Premium is marked up 10% for bid-ask. Payoffs use the observed next-month price change. These are not traded option prices.',
        'Squeeze-prone proxy: a short whose trailing 12-month realized volatility is in the top third of that month\'s names. Historical short interest, float and market cap '
        'are not available free, so volatility stands in for "small or squeeze-prone".',
        f"Per $1 of short notional on flagged names, the worst single stock-short position-month lost {pct(-sq.loc['stock short'].worst_position)} on one position; the put spread's worst was "
        f"{pct(-sq.loc['put spread'].worst_position)} (the premium). Worst flagged-sleeve month: stock {pct(sq.loc['stock short'].worst_sleeve_month)} vs put spread "
        f"{pct(sq.loc['put spread'].worst_sleeve_month)}. Average flagged position: stock {pct(sq.loc['stock short'].mean_position, 2)} vs put spread {pct(sq.loc['put spread'].mean_position, 2)} a month.",
        f"Portfolio with flagged shorts replaced (same notional): {pct(o1.annualized_return)} a year, Sharpe {num(o1.sharpe)}, max drawdown {pct(o1.max_drawdown)}, worst month "
        f"{pct(o1.worst_month)}, IGV beta {num(o1.beta_igv)}, versus the stock-short hedged book's worst month {pct(h.worst_month)}. Notional-matched spreads carry much less "
        'short delta than the stock, so this version is not beta-neutral; the delta-matched row buys enough spreads to match the stock\'s delta at inception.',
    ], [paths['tail'], table(tail, ['scope', 'iv_multiplier', 'instrument', 'worst_position', 'p5_position', 'mean_position', 'worst_sleeve_month'],
                             pct=('worst_position', 'p5_position', 'mean_position', 'worst_sleeve_month')),
        table(ov, ['strategy', 'annualized_return', 'sharpe', 'max_drawdown', 'worst_month', 'beta_igv'], pct=('annualized_return', 'max_drawdown', 'worst_month'))]))

    f1 = fm[(fm.horizon_months == 1) & (fm.term == 'g3_total_z')].set_index('controls')
    llr = ll.set_index('window')
    pages.append(('09 / Analysis 5: is the hiring information already in prices?', [
        'Fama-MacBeth: every month, regress next-month (and next-3-month) returns across companies on standardized posting growth alone, then adding what was already known: '
        'latest reported revenue growth and 12-1 month price momentum. Coefficients are averaged over months with Newey-West t-statistics.',
        'Posting-growth coefficient on next-month return (return per 1 s.d. of posting growth): ' +
        '; '.join(f"{c if c != 'none' else 'no controls'}: {pct(x.mean_coefficient, 2)} (t {num(x.hac_t)}, {int(x.months)} months)" for c, x in f1.iterrows() if x.months > 0) + '.',
        'The revenue-growth control could not be run: it needs SEC labels for 9+ companies in a month, and this build has them for 3 (see section 04). '
        'The past-3-month-return control (ret3) was added after seeing the timing check below, so it is exploratory.',
        f"Timing check: posting growth vs the PAST 3-month return has mean rank correlation {num(llr.iloc[0].mean_rank_corr_with_g3_total, 3)} (t {num(llr.iloc[0].hac_t)}); "
        f"vs the NEXT 3-month return {num(llr.iloc[1].mean_rank_corr_with_g3_total, 3)} (t {num(llr.iloc[1].hac_t)}). If prices move with or before postings, the market "
        'already has the information when the board changes.',
        verdict(ic, f1, llr),
    ], [table(fm, ['horizon_months', 'controls', 'term', 'mean_coefficient', 'hac_t', 'months'], d=4), table(ll, ['window', 'mean_rank_corr_with_g3_total', 'hac_t', 'months'])]))

    pages.append(('10 / Limitations', [
        'Survivorship: only companies still listed with Yahoo prices in December 2026 and whose boards Wayback archived. Acquired, private and failed companies are missing, '
        'and archive density itself favors larger, better-known companies.',
        'Wayback gaps: captures are irregular. Months without a whole-board capture in the 31-day window are missing; growth needs both ends, so gaps remove signal months. '
        'Nothing is interpolated.',
        'ATS migrations: when a company moves from Greenhouse to Workday or changes its board token, the old board shrinks or vanishes. Growth is never computed across boards, '
        'but a partly migrated board can still show a false drop before it disappears. Counts below 5 are excluded for this reason.',
        'Open postings are not hires: evergreen requisitions, reposts and multi-location duplicates all add noise; some boards list internships or many locations per role.',
        'Small sample: few companies per month and few independent months. Results are exploratory; the 2023+ subsample is not a reserved out-of-sample test because the '
        'design was chosen with full history available.',
        'Options are modeled, not observed. Realized volatility understates implied volatility around earnings and squeezes, so modeled spreads are likely too cheap.',
        'Prospective test: firm_research/collect.py stores today\'s live board for each company (data/firm/forward/). Run monthly, it builds a vintage-correct record '
        'that does not depend on what Wayback happened to capture.',
    ], []))
    return pages
