"""Version 2 analyses: firm-level posting growth vs revenue, prices, and a beta-hedged long/short.

All portfolio accounting runs through real_research.engine (same costs, same ledger).
Every number is computed from observed postings, observed prices and SEC first
reports. The put-spread overlay is the only modeled quantity (Black-Scholes with
trailing realized volatility standing in for implied volatility) and is labelled so.

python -m firm_research.analyze
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from real_research.analyze import ridge, hac_regression, zscore
from real_research.engine import Costs, run, metrics

MIN_NAMES = 9            # at least 3 names per tercile
BETA_WINDOW = 36         # trailing months for beta
BETA_MIN = 24            # minimum observations for a beta estimate
PRIMARY = 'g3_total'     # fixed before looking at results: 3-month total posting growth (v1 used 3-month aggregate growth)
SIGNALS = ['g3_total', 'g6_total', 'g3_rd', 'g3_gtm', 'g6_rd', 'g6_gtm']
SPREAD_LOW = 0.80        # put spread: long 100% put, short 80% put, one month
OPTION_MARKUP = 0.10     # premium paid = model value x 1.10 for bid-ask
IV_MULTIPLIERS = [1.0, 1.25]  # realized vol x multiplier as implied vol input (implied usually exceeds realized)


# ------------------------------------------------------------------ load
def load(root):
    root = Path(root); manifest = json.loads((root / 'manifest.json').read_text())
    if manifest.get('data_mode') != 'historical':
        raise ValueError('Real historical observations are required')
    for name, digest in manifest['normalized_hashes'].items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Input changed: {name}')
    post = pd.read_csv(root / 'postings.csv', parse_dates=['month'])
    prices = pd.read_csv(root / 'prices.csv', parse_dates=['date'])
    fund = pd.read_csv(root / 'fundamentals.csv', parse_dates=['period_end', 'available_at'])
    if post.duplicated(['month', 'ticker']).any() or prices.duplicated(['date', 'ticker']).any():
        raise ValueError('Duplicate observed keys')
    if (post.total < manifest['min_total']).any() or post.total.isna().any():
        raise ValueError('Postings file must contain only valid whole-board counts')
    ts = pd.to_datetime(post.snapshot_timestamp.astype(str), format='%Y%m%d%H%M%S')
    if (ts > post.month + pd.Timedelta(hours=20)).any():
        raise ValueError('Snapshot after decision time')
    if (prices.adjusted_close <= 0).any():
        raise ValueError('Invalid prices')
    return post, prices, fund, manifest


# ------------------------------------------------------------------ features
def posting_growth(post):
    """Log growth over 3/6 months, only when both ends come from the same board (ATS + token)."""
    post = post.sort_values(['ticker', 'month']).copy()
    post['board'] = post.ats + ':' + post.token
    out = []
    for t, g in post.groupby('ticker'):
        g = g.set_index('month')
        full = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq='ME'))
        for h in (3, 6):
            prev = full.shift(h)
            same = full.board == prev.board
            full[f'g{h}_total'] = np.where(same, np.log(full.total / prev.total), np.nan)
            for f in ('rd', 'gtm'):
                full[f'g{h}_{f}'] = np.where(same, np.log((full[f] + 1) / (prev[f] + 1)), np.nan)
        full = full[full.total.notna()].copy(); full['ticker'] = t
        out.append(full.rename_axis('date').reset_index())
    return pd.concat(out, ignore_index=True)


def market_features(prices, bench='IGV'):
    levels = prices.pivot(index='date', columns='ticker', values='adjusted_close').sort_index()
    returns = levels.pct_change(fill_method=None)
    momentum = levels.shift(1) / levels.shift(12) - 1           # v1 definition: 12-1 month, lagged one month
    vol12 = returns.rolling(12, min_periods=12).std() * np.sqrt(12)
    betas = {}
    for b in ('IGV', 'QQQ'):
        rb = returns[b]
        cov = returns.rolling(BETA_WINDOW, min_periods=BETA_MIN).cov(rb)
        var = rb.rolling(BETA_WINDOW, min_periods=BETA_MIN).var()
        raw = cov.div(var, axis=0)
        betas[b] = (0.67 * raw + 0.33).clip(0.25, 3.0)          # Blume adjustment toward 1, bounded
    return levels, returns, momentum, vol12, betas


def panel(post, prices, fund):
    g = posting_growth(post)
    levels, returns, momentum, vol12, betas = market_features(prices)
    rows = []
    for _, r in g.iterrows():
        d, t = r.date, r.ticker
        if t not in levels.columns or d not in levels.index or pd.isna(levels.at[d, t]):
            continue
        past3 = levels.at[d, t] / levels[t].shift(3).at[d] - 1      # return over (t-3, t], known at the t close
        rows.append(dict(r, momentum=momentum.at[d, t], ret3=past3, vol12=vol12.at[d, t], beta_igv=betas['IGV'].at[d, t],
                         beta_qqq=betas['QQQ'].at[d, t]))
    p = pd.DataFrame(rows)
    # latest SEC first report available strictly before the decision date (v1 rule)
    f = fund.sort_values('available_at')
    known = []
    for _, r in p.iterrows():
        k = f[(f.ticker == r.ticker) & (f.available_at < r.date) & ((r.date - f.period_end).dt.days < 550)]
        if len(k):
            k = k.sort_values('period_end').iloc[-1]
            known.append((k.revenue_growth, k.operating_margin, k.available_at, k.period_end))
        else:
            known.append((np.nan, np.nan, pd.NaT, pd.NaT))
    p[['growth', 'profitability', 'fundamental_available_at', 'fundamental_period']] = pd.DataFrame(known, index=p.index)
    for s in SIGNALS + ['growth', 'momentum', 'ret3']:
        p[s + '_z'] = p.groupby('date')[s].transform(lambda x: zscore(x) if x.notna().sum() >= 3 else x * np.nan)
    return p, levels, returns, betas


def forward_returns(returns, h):
    fwd = pd.DataFrame(1.0, index=returns.index, columns=returns.columns)
    for k in range(1, h + 1):
        fwd = fwd * (1 + returns.shift(-k))
    return fwd - 1


# ------------------------------------------------------------------ statistics
def nw_mean(x, lags):
    """Mean and Newey-West t-stat of a time series."""
    x = pd.Series(x).dropna().to_numpy()
    n = len(x)
    if n < 6:
        return np.nan, np.nan, n
    u = x - x.mean(); s = (u @ u) / n
    for l in range(1, min(lags, n - 1) + 1):
        s += 2 * (1 - l / (lags + 1)) * (u[l:] @ u[:-l]) / n
    se = np.sqrt(max(s, 1e-18) / n)
    return x.mean(), x.mean() / se, n


def information_coefficients(p, returns, betas):
    out, series = [], []
    for h in (1, 3, 6):
        fwd = forward_returns(returns, h)
        bench = forward_returns(returns[['IGV']], h)['IGV']
        for sig in SIGNALS:
            ics = []
            for d, g in p.dropna(subset=[sig]).groupby('date'):
                if d not in fwd.index:
                    continue
                y = fwd.loc[d, g.ticker].to_numpy()
                resid = y - g.beta_igv.to_numpy() * bench.loc[d]
                ok = np.isfinite(y)                      # raw IC: every name with a forward return
                if ok.sum() < MIN_NAMES:
                    continue
                x = g[sig].to_numpy()
                raw = pd.Series(x[ok]).rank().corr(pd.Series(y[ok]).rank())
                okr = np.isfinite(resid)                 # beta-residual IC: names with a beta estimate
                res = pd.Series(x[okr]).rank().corr(pd.Series(resid[okr]).rank()) if okr.sum() >= MIN_NAMES else np.nan
                ics.append(dict(date=d, signal=sig, horizon=h, rank_ic=raw, rank_ic_beta_residual=res, n=int(ok.sum())))
            ics = pd.DataFrame(ics); series.append(ics)
            if ics.empty:
                continue
            lags = max(3, h)
            m, t, n = nw_mean(ics.rank_ic, lags); mr, tr, _ = nw_mean(ics.rank_ic_beta_residual, lags)
            out.append(dict(signal=sig, horizon_months=h, months=n, independent_months=n // h, avg_names=ics.n.mean(),
                            mean_rank_ic=m, hac_t=t, mean_rank_ic_beta_residual=mr, hac_t_beta_residual=tr,
                            share_positive=(ics.rank_ic > 0).mean(), hac_lags=lags))
    return pd.DataFrame(out), pd.concat(series, ignore_index=True)


def fama_macbeth(p, returns, horizon=1, controls=('growth_z', 'momentum_z'), signal=PRIMARY + '_z'):
    """Monthly cross-sectional OLS of forward return on posting growth plus what is already known."""
    fwd = forward_returns(returns, horizon)
    cols = [signal, *controls]
    coefs = []
    for d, g in p.dropna(subset=cols).groupby('date'):
        if d not in fwd.index or len(g) < MIN_NAMES:
            continue
        y = fwd.loc[d, g.ticker].to_numpy(); ok = np.isfinite(y)
        if ok.sum() < MIN_NAMES:
            continue
        x = np.column_stack([np.ones(ok.sum()), g[cols].to_numpy()[ok]])
        b = np.linalg.lstsq(x, y[ok], rcond=None)[0]
        coefs.append(dict(date=d, n=int(ok.sum()), **dict(zip(['intercept', *cols], b))))
    coefs = pd.DataFrame(coefs)
    if coefs.empty:
        return pd.DataFrame([dict(term=signal, horizon_months=horizon, mean_coefficient=np.nan, hac_t=np.nan, months=0,
                                  independent_months=0, controls='+'.join(controls) or 'none')])
    rows = []
    for c in ['intercept', *cols]:
        if c in coefs:
            m, t, n = nw_mean(coefs[c], max(3, horizon))
            rows.append(dict(term=c, horizon_months=horizon, mean_coefficient=m, hac_t=t, months=n,
                             independent_months=n // horizon, controls='+'.join(controls) or 'none'))
    return pd.DataFrame(rows)


def lead_lag(p, returns):
    """Does the price move before the postings do? Rank corr of posting growth with past and future 3m returns."""
    past = (1 + returns).rolling(3).apply(np.prod, raw=True) - 1
    fut = forward_returns(returns, 3)
    rows = []
    for lab, frame in (('past 3m return (t-3..t)', past), ('next 3m return (t..t+3)', fut)):
        ics = []
        for d, g in p.dropna(subset=[PRIMARY]).groupby('date'):
            if d not in frame.index:
                continue
            y = frame.loc[d, g.ticker].to_numpy(); ok = np.isfinite(y)
            if ok.sum() >= MIN_NAMES:
                ics.append(pd.Series(g[PRIMARY].to_numpy()[ok]).rank().corr(pd.Series(y[ok]).rank()))
        m, t, n = nw_mean(ics, 3)
        rows.append(dict(window=lab, mean_rank_corr_with_g3_total=m, hac_t=t, months=n))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ revenue forecasts
def revenue_forecasts(p, fund, end):
    """v1 ridge framework: next reported quarter's YoY revenue growth, SEC first reports, label maturity rules."""
    parts = []
    for t, g in p.groupby('ticker'):
        f = fund[fund.ticker == t].sort_values('period_end')
        if f.empty:
            continue
        m = pd.merge_asof(g.sort_values('date'), f[['period_end', 'available_at', 'revenue_growth']].rename(columns={
            'period_end': 'target_period', 'available_at': 'label_available_at', 'revenue_growth': 'target'}),
            left_on='date', right_on='target_period', direction='forward', allow_exact_matches=False)
        parts.append(m[(m.target_period - m.date).dt.days <= 110])
    base = ['growth', 'profitability', 'momentum']
    models = {'baseline': base, 'plus_total_postings': base + ['g3_total', 'g6_total'],
              'plus_function_postings': base + ['g3_total', 'g6_total', 'g3_rd', 'g3_gtm', 'g6_rd', 'g6_gtm']}
    d = pd.concat(parts).dropna(subset=sorted(set(sum(models.values(), []))))   # identical rows for every model
    rows = []
    for date, g in d[d.date >= '2019-01-01'].groupby('date'):
        train = d[(d.date < date) & (d.label_available_at < date)].dropna(subset=['target'])
        train = train.sort_values('date').drop_duplicates(['ticker', 'target_period'], keep='last')
        if len(train) < 50 or train.target_period.nunique() < 8:
            continue
        for model, cols in models.items():
            for (_, row), pred in zip(g.iterrows(), ridge(train, g, cols)):
                rows.append(dict(date=date, ticker=row.ticker, model=model, prediction=pred, target=row.target,
                                 latest_reported_growth=row.growth, target_period=row.target_period,
                                 label_available_at=row.label_available_at, train_n=len(train),
                                 max_training_label=train.label_available_at.max()))
    pred = pd.DataFrame(rows, columns=['date', 'ticker', 'model', 'prediction', 'target', 'latest_reported_growth', 'target_period',
                                       'label_available_at', 'train_n', 'max_training_label'])
    scores = []
    if pred.empty:
        return pred, pd.DataFrame(columns=['split', 'model', 'n', 'companies', 'quarters', 'rmse', 'mae', 'mse_change_vs_baseline',
                                           't_mse_change_quarter_clustered']), d
    for split, a, b in (('development', '2019-01-01', '2022-12-31'), ('test', '2023-01-01', end), ('all', '2019-01-01', end)):
        s = pred[(pred.date >= a) & (pred.date <= b) & (pred.label_available_at <= pd.Timestamp(end))].dropna(subset=['target'])
        s = s.sort_values('date').drop_duplicates(['ticker', 'target_period', 'model'], keep='last')
        if s.empty:
            continue
        base_err = s[s.model == 'baseline'].set_index(['ticker', 'target_period'])
        for model, g in s.groupby('model'):
            e = g.prediction - g.target
            row = dict(split=split, model=model, n=len(g), companies=g.ticker.nunique(), quarters=g.target_period.dt.to_period('Q').nunique(),
                       rmse=np.sqrt(np.mean(e ** 2)), mae=np.mean(np.abs(e)))
            if model != 'baseline':
                j = g.set_index(['ticker', 'target_period']).join(base_err[['prediction']], rsuffix='_base').dropna()
                diff = (j.prediction - j.target) ** 2 - (j.prediction_base - j.target) ** 2
                q = diff.groupby(j.index.get_level_values('target_period').to_period('Q')).mean()   # cluster by calendar quarter
                row.update(mse_change_vs_baseline=diff.mean(),
                           t_mse_change_quarter_clustered=q.mean() / (q.std(ddof=1) / np.sqrt(len(q))) if len(q) > 2 and q.std() > 0 else np.nan)
            scores.append(row)
    return pred, pd.DataFrame(scores), d


def revenue_acceleration_regression(d):
    """Pooled: (next reported growth - latest reported growth) on posting growth, HAC by month order."""
    x = d.dropna(subset=['target', 'growth']).copy()
    x = x.sort_values('date').drop_duplicates(['ticker', 'target_period'], keep='last')
    x['acceleration'] = x.target - x.growth
    out = []
    for sig in ('g3_total', 'g6_total', 'g6_rd', 'g6_gtm'):
        y = x.dropna(subset=[sig]).sort_values('date').copy()
        y[sig + '_std'] = (y[sig] - y[sig].mean()) / y[sig].std()
        r = hac_regression(y, 'acceleration', [sig + '_std', 'growth'], 4)
        if not r.empty:
            r['signal'] = sig; out.append(r)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


# ------------------------------------------------------------------ portfolios
def tercile_targets(p, returns, signal=PRIMARY, hedge='IGV', min_names=MIN_NAMES):
    """Long top tercile / short bottom tercile. hedge=None -> +0.5/-0.5 dollar neutral.
    hedge='IGV'/'QQQ' -> book sizes a, b with a+b=1 and a*beta_long = b*beta_short."""
    w = pd.DataFrame(0.0, index=returns.index, columns=returns.columns)
    book = []
    bcol = {'IGV': 'beta_igv', 'QQQ': 'beta_qqq', None: 'beta_igv'}[hedge]
    for d, g in p.dropna(subset=[signal, bcol]).groupby('date'):
        if d not in w.index or len(g) < min_names:
            continue
        g = g.sort_values([signal, 'ticker']); n = len(g) // 3
        shorts, longs = g.iloc[:n], g.iloc[-n:]
        bl, bs = longs[bcol].mean(), shorts[bcol].mean()
        a, b = (0.5, 0.5) if hedge is None else (bs / (bl + bs), bl / (bl + bs))
        w.loc[d, longs.ticker] = a / n
        w.loc[d, shorts.ticker] = -b / n
        book.append(dict(date=d, names=len(g), per_side=n, long_book=a, short_book=b, beta_long=bl, beta_short=bs,
                         ex_ante_beta=a * bl - b * bs, shorts=' '.join(shorts.ticker), longs=' '.join(longs.ticker)))
    return w, pd.DataFrame(book)


def bs_put(s, k, sigma, t):
    d1 = (np.log(s / k) + 0.5 * sigma ** 2 * t) / (sigma * np.sqrt(t)); d2 = d1 - sigma * np.sqrt(t)
    return k * norm.cdf(-d2) - s * norm.cdf(-d1), norm.cdf(d1) - 1


def put_spread(sigma, next_return, iv_mult=1.0):
    """Per $1 of underlying notional: premium paid, spread delta, payoff at one-month expiry. r = 0 (v1 cash rate)."""
    sig = sigma * iv_mult; t = 1 / 12
    p1, d1 = bs_put(1.0, 1.0, sig, t); p2, d2 = bs_put(1.0, SPREAD_LOW, sig, t)
    premium = (p1 - p2) * (1 + OPTION_MARKUP)
    st = 1 + next_return
    payoff = np.maximum(1 - st, 0) - np.maximum(SPREAD_LOW - st, 0)
    return premium, d1 - d2, payoff


def overlay_returns(p, returns, book, sizing='notional', scope='squeeze', iv_mult=1.0):
    """Replace flagged stock shorts with one-month put spreads. Returns (asset returns incl. PS_ legs, targets, rows).

    squeeze-prone proxy = trailing 12m realized vol in the top third of that month's eligible names
    (no free historical short-interest, float or market-cap data in this build)."""
    w, _ = tercile_targets(p, returns)
    rets = returns.copy(); extra = {}; tw = w.copy(); rows = []
    vol_cut = p.groupby('date').vol12.quantile(2 / 3)
    for d in book.date:
        shorts = w.columns[w.loc[d] < 0]
        i = returns.index.get_loc(d)
        if i + 1 >= len(returns.index):
            continue
        nxt = returns.index[i + 1]
        g = p[p.date == d].set_index('ticker')
        for s in shorts:
            sigma = g.at[s, 'vol12'] if s in g.index else np.nan
            flagged = scope == 'all' or (np.isfinite(sigma) and sigma >= vol_cut.get(d, np.inf))
            r1 = returns.at[nxt, s]
            if not flagged or not np.isfinite(sigma) or not np.isfinite(r1):
                continue
            prem, delta, pay = put_spread(sigma, r1, iv_mult)
            col = 'PS_' + s
            extra.setdefault(col, pd.Series(np.nan, index=returns.index))
            extra[col].at[nxt] = pay / prem - 1
            notional = -w.at[d, s] * (1 / abs(delta) if sizing == 'delta' else 1.0)
            notional = min(notional, 3 * -w.at[d, s])
            tw.at[d, s] = 0.0
            tw.loc[d, col] = notional * prem
            rows.append(dict(date=d, ticker=s, sigma=sigma, premium_per_notional=prem, spread_delta=delta, next_return=r1,
                             stock_short_return=-r1, put_spread_return_per_notional=pay - prem, notional=notional,
                             weight_stock_short=w.at[d, s], weight_premium=notional * prem))
    for col, srs in extra.items():
        rets[col] = srs
    tw = tw.reindex(columns=rets.columns).fillna(0.0)
    return rets, tw, pd.DataFrame(rows)


def portfolio_metrics(ledger, returns, label):
    r = ledger.net_return
    out = dict(strategy=label, **metrics(ledger, returns['IGV']))
    out['annualized_gross_return'] = float((1 + ledger.gross_return).prod() ** (12 / len(ledger)) - 1)
    for b in ('IGV', 'QQQ', 'SPY'):
        both = pd.concat([r, returns[b]], axis=1).dropna()
        out[f'beta_{b.lower()}'] = both.iloc[:, 0].cov(both.iloc[:, 1]) / both.iloc[:, 1].var()
        out[f'corr_{b.lower()}'] = both.iloc[:, 0].corr(both.iloc[:, 1])
    out['worst_month'] = float(r.min())
    return out


def run_portfolios(p, returns, start, end):
    r = returns.loc[start:end]; pp = p[(p.date >= start) & (p.date <= end)]
    specs = {'hedged_beta_igv': dict(hedge='IGV'), 'unhedged_dollar_neutral': dict(hedge=None), 'hedged_beta_qqq': dict(hedge='QQQ')}
    ledgers, books, perf = {}, {}, []
    for name, kw in specs.items():
        w, book = tercile_targets(pp, r, **kw)
        bt = run(r, w); ledgers[name] = bt.ledger; books[name] = book
        active = bt.ledger[bt.ledger.gross_exposure > 0].index
        live = bt.ledger.loc[active.min():] if len(active) else bt.ledger
        perf.append(dict(portfolio_metrics(live, r.loc[live.index], name), sample='full'))
        for lab, a, b in (('2018-2022', '2018-01-01', '2022-12-31'), ('2023-2026', '2023-01-01', end)):
            sl = live.loc[a:b]
            if 6 < len(sl) < len(live):
                perf.append(dict(portfolio_metrics(sl, r.loc[sl.index], name), sample=lab))
    # After-the-fact sensitivity (labelled as such): v1's 6-name minimum instead of the pre-set 9.
    for name, kw in (('hedged_beta_igv', dict(hedge='IGV')), ('unhedged_dollar_neutral', dict(hedge=None))):
        w6, b6 = tercile_targets(pp, r, min_names=6, **kw)
        bt = run(r, w6); live = bt.ledger.loc[b6.date.min():]
        perf.append(dict(portfolio_metrics(live, r.loc[live.index], name), sample='full, 6-name minimum (post-hoc)',
                         traded_months=len(b6)))
    for name in specs:
        perf_rows = [x for x in perf if x['strategy'] == name and x['sample'] == 'full']
        for x in perf_rows:
            x['traded_months'] = len(books[name])
    costs = []
    w, _ = tercile_targets(pp, r, hedge='IGV')
    for bps in (0, 5, 10, 25, 50):
        bt = run(r, w, Costs(commission_bps=bps, slippage_bps=0))
        live = bt.ledger[bt.ledger.index >= books['hedged_beta_igv'].date.min()]
        costs.append(dict(one_way_bps=bps, **portfolio_metrics(live, r.loc[live.index], 'hedged_beta_igv')))
    return ledgers, books, pd.DataFrame(perf), pd.DataFrame(costs)


def run_overlays(p, returns, start, end, book):
    r = returns.loc[start:end]; pp = p[(p.date >= start) & (p.date <= end)]
    out, legs, ledgers = [], [], {}
    w, _ = tercile_targets(pp, r)
    base = run(r, w).ledger
    first = book.date.min()
    for scope in ('squeeze', 'all'):
        for sizing in ('notional', 'delta'):
            for iv in IV_MULTIPLIERS:
                rets, tw, rows = overlay_returns(pp, r, book, sizing, scope, iv)
                bt = run(rets, tw)
                name = f'overlay_{scope}_{sizing}_iv{iv:g}'
                live = bt.ledger.loc[first:]
                out.append(dict(portfolio_metrics(live, rets.loc[live.index], name), scope=scope, sizing=sizing, iv_multiplier=iv,
                                replaced_positions=len(rows)))
                ledgers[name] = bt.ledger
                if sizing == 'notional':
                    rows['scope'] = scope; rows['iv_multiplier'] = iv; legs.append(rows)
    out.append(dict(portfolio_metrics(base.loc[first:], r.loc[first:], 'stock_shorts_hedged_beta_igv'), scope='none', sizing='', iv_multiplier=np.nan,
                    replaced_positions=0))
    return pd.DataFrame(out), pd.concat(legs, ignore_index=True), ledgers, base


def short_side_tail(legs):
    """Worst outcomes per $1 of short notional for the replaced names: stock short vs put spread."""
    rows = []
    for (scope, iv), g in legs.groupby(['scope', 'iv_multiplier']):
        for lab, col in (('stock short', 'stock_short_return'), ('put spread', 'put_spread_return_per_notional')):
            x = g[col].sort_values()
            monthly = g.groupby('date')[col].mean().sort_values()
            rows.append(dict(scope=scope, iv_multiplier=iv, instrument=lab, positions=len(x), months=g.date.nunique(),
                             worst_position=x.iloc[0], p1_position=x.quantile(.01), p5_position=x.quantile(.05),
                             mean_position=x.mean(), worst_sleeve_month=monthly.iloc[0],
                             avg_3_worst_sleeve_months=monthly.iloc[:3].mean(), mean_sleeve_month=monthly.mean()))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ main
def analyze(root='data/firm', output='reports/firm'):
    from .report import report
    out = Path(output); out.mkdir(parents=True, exist_ok=True)
    post, prices, fund, manifest = load(root)
    end = manifest['analysis_end']
    p, levels, returns, betas = panel(post, prices, fund)
    p.to_csv(out / 'features.csv', index=False)
    counts = p.dropna(subset=[PRIMARY]).groupby('date').ticker.nunique()
    eligible = counts[counts >= MIN_NAMES]
    if eligible.empty:
        raise ValueError('No month has enough companies with posting growth')
    start = eligible.index.min()
    # 1 revenue
    pred, scores, rev_rows = revenue_forecasts(p, fund, end)
    pred.to_csv(out / 'revenue_predictions.csv', index=False); scores.to_csv(out / 'revenue_forecast_scores.csv', index=False)
    accel = revenue_acceleration_regression(rev_rows); accel.to_csv(out / 'revenue_acceleration_regression.csv', index=False)
    # 2 prices
    ic, ic_series = information_coefficients(p, returns, betas)
    ic.to_csv(out / 'information_coefficients.csv', index=False); ic_series.to_csv(out / 'information_coefficients_monthly.csv', index=False)
    # 3 portfolio
    ledgers, books, perf, costs = run_portfolios(p, returns, start, end)
    for k, v in ledgers.items():
        v.to_csv(out / f'{k}_ledger.csv')
    for k, v in books.items():
        v.to_csv(out / f'{k}_book.csv', index=False)
    perf.to_csv(out / 'portfolio_performance.csv', index=False); costs.to_csv(out / 'cost_sensitivity.csv', index=False)
    # 4 overlay
    ov, legs, ov_ledgers, base = run_overlays(p, returns, start, end, books['hedged_beta_igv'])
    ov.to_csv(out / 'put_spread_overlay_performance.csv', index=False); legs.to_csv(out / 'put_spread_legs.csv', index=False)
    tail = short_side_tail(legs); tail.to_csv(out / 'short_side_tail.csv', index=False)
    for k in ('overlay_squeeze_notional_iv1', 'overlay_squeeze_delta_iv1'):
        ov_ledgers[k].to_csv(out / f'{k}_ledger.csv')
    # 5 hypothesis
    fm = pd.concat([fama_macbeth(p, returns, h, c) for h in (1, 3) for c in ((), ('growth_z',), ('momentum_z',), ('ret3_z',), ('momentum_z', 'ret3_z'), ('growth_z', 'momentum_z'))], ignore_index=True)
    fm.to_csv(out / 'fama_macbeth.csv', index=False)
    ll = lead_lag(p, returns); ll.to_csv(out / 'lead_lag.csv', index=False)
    coverage = post.pivot_table(index='month', columns='ticker', values='total', aggfunc='first')
    coverage = coverage.reindex(pd.date_range(coverage.index.min(), coverage.index.max(), freq='ME'))
    audit = dict(data_mode='historical', analysis_end=end, first_month_with_9_names=str(start.date()),
                 first_trade_date=str(books['hedged_beta_igv'].date.min().date()), traded_months=int(len(books['hedged_beta_igv'])),
                 universe=sorted(post.ticker.unique()), companies_with_growth=int(p.dropna(subset=[PRIMARY]).ticker.nunique()),
                 posting_rows=len(post), growth_rows=int(p[PRIMARY].notna().sum()), portfolio_months=int(len(eligible)),
                 median_names_per_month=float(eligible.median()), first_posting_month=str(post.month.min().date()),
                 last_posting_month=str(post.month.max().date()), revenue_rows=int(len(rev_rows)),
                 revenue_companies=sorted(rev_rows.ticker.unique().tolist()) if len(rev_rows) else [],
                 primary_signal=PRIMARY, hedge_benchmark='IGV', beta=f'{BETA_WINDOW}m trailing monthly, Blume 0.67/0.33, clipped 0.25-3',
                 costs=dict(one_way_bps=10, borrow_bps_annual=100, cash_rate=0),
                 option_model=dict(model='Black-Scholes, r=0, 1-month, K=100%/80%', iv_input='trailing 12m realized vol x {1.0,1.25}',
                                   markup=OPTION_MARKUP, label='APPROXIMATION - no historical option prices used'),
                 source_manifest_retrieved=manifest['retrieved_at'], normalized_hashes=manifest['normalized_hashes'])
    (out / 'audit.json').write_text(json.dumps(audit, indent=2, default=str) + '\n')
    load(root)
    report(out, audit, dict(post=post, panel=p, coverage=coverage, scores=scores, accel=accel, ic=ic, ic_series=ic_series,
                            perf=perf, costs=costs, ledgers=ledgers, books=books, overlay=ov, tail=tail, legs=legs,
                            ov_ledgers=ov_ledgers, fm=fm, lead_lag=ll, returns=returns, manifest=manifest))
    print(perf[perf['sample'] == 'full'][['strategy', 'annualized_return', 'sharpe', 'max_drawdown', 'beta_igv', 'corr_spy']].to_string(index=False))
    print(scores.to_string(index=False)); print(ic[ic.signal == PRIMARY].to_string(index=False))
    return audit


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--data', default='data/firm'); a.add_argument('--output', default='reports/firm')
    x = a.parse_args(); analyze(x.data, x.output)
