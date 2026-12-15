"""Choose the verified universe from parsed snapshots, log every drop, attach prices and SEC labels, write data/firm.

Inclusion rules (fixed before looking at returns):
  * the board is a whole-board listing on Greenhouse, Lever or Ashby, archived by the Wayback Machine
  * identity: at least half of a board's parsed snapshots mention the company (name or domain)
  * at least MIN_MONTHS valid month-end counts and MIN_GROWTH 3-month growth observations on one board
  * Yahoo still serves the ticker's adjusted prices (delisted/renamed names drop: survivorship)
"""
import os
from pathlib import Path

import numpy as np
import pandas as pd

from . import http
from .download import MIN_TOTAL, market, finalize, LAST_MONTH, yahoo
from .universe import CANDIDATES

MIN_MONTHS = 12
MIN_GROWTH = 6


def growth_obs(rows):
    m = rows.set_index('month').sort_index()
    full = m.reindex(pd.date_range(m.index.min(), m.index.max(), freq='ME'))
    return int((full.total.notna() & full.total.shift(3).notna()).sum())


def choose(snaps, captures=None):
    snaps = snaps.copy()
    snaps['month'] = pd.to_datetime(snaps.month)
    snaps['board'] = snaps.ats + ':' + snaps.token
    parsed = snaps[snaps.total.notna()]
    valid = parsed[parsed.total >= MIN_TOTAL]
    ident = valid.groupby(['ticker', 'board']).identity_match.mean()
    kept, log = [], []
    for t in CANDIDATES:
        tried = ', '.join(f'{a}:{k}' for a, k in CANDIDATES[t][1])
        s = snaps[snaps.ticker == t]
        if s.empty and captures is not None and (captures.ticker == t).any():
            c = captures[captures.ticker == t]
            ts = pd.to_datetime(c.timestamp.astype(str), format='%Y%m%d%H%M%S')
            log.append(dict(ticker=t, status='dropped', reason=f'only {ts.dt.to_period("M").nunique()} calendar months with any whole-board capture '
                            f'({len(c)} captures, {ts.min().date()} to {ts.max().date()}); below the {MIN_MONTHS}-month minimum, not fetched', tried=tried)); continue
        if s.empty:
            log.append(dict(ticker=t, status='dropped', reason='no whole-board Wayback capture for any tried token (board likely on Workday/iCIMS/own site, or token wrong)', tried=tried)); continue
        v = valid[valid.ticker == t]
        if v.empty:
            n_parsed = parsed[parsed.ticker == t].shape[0]
            log.append(dict(ticker=t, status='dropped', reason=f'captures found but none parsed to >= {MIN_TOTAL} postings ({len(s)} board-months tried, {n_parsed} parsed)', tried=tried)); continue
        boards = [b for b in v.board.unique() if ident.get((t, b), 0) >= 0.5]
        if not boards:
            log.append(dict(ticker=t, status='dropped', reason='company name/domain not found in archived board bodies (identity unverified)', tried=tried)); continue
        v = v[v.board.isin(boards)]
        size = v.groupby('board').month.nunique()
        v = v.assign(_rank=v.board.map(size)).sort_values(['month', '_rank'], ascending=[True, False]).drop_duplicates('month')
        months, growth = v.month.nunique(), max(growth_obs(g) for _, g in v.groupby('board'))
        if months < MIN_MONTHS or growth < MIN_GROWTH:
            log.append(dict(ticker=t, status='dropped', reason=f'too little history: {months} valid months, {growth} 3-month growth pairs', tried=tried,
                            boards=' '.join(boards), first_month=v.month.min().date(), last_month=v.month.max().date())); continue
        kept.append(v.drop(columns=['_rank']))
        log.append(dict(ticker=t, status='kept', reason='', tried=tried, boards=' '.join(f'{b}({size[b]}m)' for b in boards),
                        first_month=v.month.min().date(), last_month=v.month.max().date(), valid_months=months, growth_pairs=growth,
                        identity_share=round(float(np.mean([ident[(t, b)] for b in boards])), 2)))
    return (pd.concat(kept, ignore_index=True) if kept else pd.DataFrame()), pd.DataFrame(log)


def fundamentals(root, tickers, refresh):
    """SEC first reports. SEC now requires a contact address in the User-Agent; with SEC_USER_AGENT set we fetch
    every name; without it we reuse v1's committed SEC file (same parser, same rules) for overlapping names only."""
    if os.environ.get('SEC_USER_AGENT'):
        from . import download
        download.SEC_UA = os.environ['SEC_USER_AGENT']
        _, fund, records = market(root, tickers, refresh, prices=False)
        fund['label_source'] = 'sec_companyfacts'
        return fund, records
    v1 = Path(__file__).resolve().parents[1] / 'data' / 'real'
    fund = pd.read_csv(v1 / 'fundamentals.csv', parse_dates=['period_end', 'available_at'])
    fund = fund[fund.ticker.isin(tickers)].copy(); fund['label_source'] = 'v1_data_real_fundamentals'
    return fund, [dict(name='v1 SEC first-report quarters (data/real/fundamentals.csv)', url='see data/real/manifest.json',
                       sha256=http.sha((v1 / 'fundamentals.csv').read_bytes()), rows=len(fund),
                       note='SEC_USER_AGENT not set: live SEC refresh refused automated clients without a contact address')]


def build(root, refresh=False):
    root = Path(root); raw = root / 'raw'
    snaps = pd.read_csv(raw / 'snapshot_rows.csv')
    chosen, log = choose(snaps, pd.read_csv(raw / 'captures.csv', dtype=str))
    keep, records, prices = [], [], []
    from .download import BENCHMARKS
    for t in log[log.status == 'kept'].ticker:
        try:
            p, rec = yahoo(t, raw, refresh)
        except http.SourceError as e:
            if 'HTTP 404' in str(e) or 'no observations' in str(e):
                log.loc[log.ticker == t, ['status', 'reason']] = ['dropped', f'no Yahoo price history (delisted or renamed): {e}']
                continue
            raise
        have = chosen[(chosen.ticker == t) & pd.to_datetime(chosen.month).isin(set(p.date))]
        if have.month.nunique() < MIN_MONTHS:
            log.loc[log.ticker == t, ['status', 'reason']] = ['dropped', f'Yahoo history for this ticker starts {p.date.min().date()}: '
                                                               f'only {have.month.nunique()} posting months fall inside it (board archived mostly before the listing date, or ticker reused)']
            continue
        chosen = chosen[(chosen.ticker != t) | pd.to_datetime(chosen.month).isin(set(p.date))]
        keep.append(t); prices.append(p); records.append(rec)
    for b in BENCHMARKS:
        p, rec = yahoo(b, raw, refresh); prices.append(p); records.append(rec)
    chosen = chosen[chosen.ticker.isin(keep)]
    chosen = chosen[pd.to_datetime(chosen.month) <= LAST_MONTH]
    fund, frec = fundamentals(root, keep, refresh)
    cols = ['month', 'ticker', 'ats', 'token', 'kind', 'snapshot_timestamp', 'snapshot_url', 'source_url', 'sha256',
            'board_title', 'identity_match', 'total', 'rd', 'gtm', 'other']
    out = chosen[cols].copy()
    out['snapshot_timestamp'] = out.snapshot_timestamp.astype('int64').astype(str)
    out['total'] = out.total.astype(int)
    for c in ('rd', 'gtm', 'other'):          # missing when a paginated board shows only page 1
        out[c] = out[c].astype('Int64')
    out['month'] = pd.to_datetime(out.month).dt.date
    finalize(root, out.sort_values(['month', 'ticker']), pd.concat(prices).sort_values(['date', 'ticker']), fund, records + frec, log)
    print(log.status.value_counts().to_string()); print(log[log.status == 'kept'][['ticker', 'boards', 'first_month', 'last_month', 'valid_months', 'growth_pairs']].to_string(index=False))
    return out, log
