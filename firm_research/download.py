"""Firm-level postings history from archived ATS job boards, plus prices and SEC fundamentals.

Stages (each raises on source failure; nothing is ever generated or filled):
  discover  - Wayback CDX listing of whole-board captures for every candidate mapping
  snapshots - fetch the capture nearest (at or before) each month-end, parse, verify identity
  market    - Yahoo monthly adjusted prices (same endpoint as v1) incl. IGV/QQQ/SPY; SEC first-report quarters
  finalize  - write normalized CSVs + manifest with source URLs and hashes

python -m firm_research.download --stage all
"""
import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import http
from .parse import summarize, board_name
from .universe import CANDIDATES, IDENTITY, ATS_LOOKUPS, listing_kind

FIRST_MONTH = '2017-01-31'
LAST_MONTH = '2026-11-30'          # last complete month before this build (2026-12-14)
WINDOW_DAYS = 31                   # capture must be within 31 days BEFORE the month-end close (no look-ahead)
CLOSE_UTC_HOUR = 20                # month-end decision at the US close; captures after 20:00 UTC that day are excluded
MIN_TOTAL = 5                      # a public software company's whole board showing <5 postings is treated as broken
BENCHMARKS = ['IGV', 'QQQ', 'SPY']
SEC_UA = 'HiringMomentumResearch/0.3 (github.com/jessieyang22/hiring-momentum)'


def month_ends():
    return pd.date_range(FIRST_MONTH, LAST_MONTH, freq='ME')


# ---------------------------------------------------------------- discover
def discover(root, workers=1, refresh=False, min_screen_months=6):
    """Two phases to keep Wayback load low.

    1. screen: one lookup per candidate token, the hosted board page (most archived form).
    2. full: every whole-board form for tokens that either showed >= min_screen_months calendar months of
       captures in the screen, or are confirmed live today by the forward collector (data/firm/forward/).
    """
    root = Path(root); raw = root / 'raw'
    live = set()
    for f in sorted((root / 'forward').glob('*.csv')):
        d = pd.read_csv(f); live |= set(zip(d.ats, d.token))

    def run_tasks(tasks):
        out_rows, urls = [], []

        def one(task):
            t, ats, tok, look = task
            url, rows = http.cdx(look, raw, refresh)
            got = [dict(ticker=t, ats=ats, token=tok, kind=k, timestamp=r['timestamp'], original=r['original'],
                        digest=r.get('digest', ''), cdx_url=url) for r in rows if (k := listing_kind(ats, tok, r['original']))]
            print(f'{t:5s} {ats:10s} {tok:22s} {look[:55]:55s} {len(got):5d}', flush=True)
            return url, got
        with ThreadPoolExecutor(workers) as ex:
            for url, got in ex.map(one, tasks):
                urls.append(url); out_rows.extend(got)
        return out_rows, urls

    maps = [(t, ats, tok) for t, (_, m) in CANDIDATES.items() for ats, tok in m]
    screen = [(t, ats, tok, ATS_LOOKUPS[ats][0].format(t=tok)) for t, ats, tok in maps]
    rows, queries = run_tasks(screen)
    months = pd.DataFrame(rows, columns=['ticker', 'ats', 'token', 'timestamp']).assign(m=lambda d: d.timestamp.str[:6]) \
        .groupby(['ats', 'token']).m.nunique() if rows else pd.Series(dtype=int)
    deep = [(t, ats, tok) for t, ats, tok in maps if months.get((ats, tok), 0) >= min_screen_months or (ats, tok) in live]
    full = [(t, ats, tok, look.format(t=tok)) for t, ats, tok in deep for look in ATS_LOOKUPS[ats][1:]]
    print(f'screened {len(screen)} tokens; full lookups for {len(deep)} tokens ({len(full)} queries)', flush=True)
    more, q2 = run_tasks(full)
    cap = pd.DataFrame(rows + more, columns=['ticker', 'ats', 'token', 'kind', 'timestamp', 'original', 'digest', 'cdx_url'])
    cap = cap.drop_duplicates(['ticker', 'ats', 'token', 'timestamp', 'original'])
    cap.to_csv(raw / 'captures.csv', index=False)
    (raw / 'cdx_queries.json').write_text(json.dumps(dict(screen=queries, full=q2,
        rule=f'full lookups when screen >= {min_screen_months} months or board live in forward collector'), indent=1))
    return cap


# ---------------------------------------------------------------- snapshots
def select_candidates(cap):
    """For every (ticker, board, month-end) the captures inside the look-back window, newest first."""
    cap = cap.copy()
    cap['ts'] = pd.to_datetime(cap.timestamp, format='%Y%m%d%H%M%S')
    rows = []
    for m in month_ends():
        m = pd.Timestamp(m)
        end = m + pd.Timedelta(hours=CLOSE_UTC_HOUR)
        w = cap[(cap.ts <= end) & (cap.ts > end - pd.Timedelta(days=WINDOW_DAYS))]
        for (t, ats, tok), g in w.groupby(['ticker', 'ats', 'token']):
            g = g.sort_values('ts', ascending=False)
            rows.append(dict(month=m, ticker=t, ats=ats, token=tok, options=g[['timestamp', 'original', 'kind', 'digest']].values.tolist()))
    return rows


def snapshot_url(ts, original):
    return f'https://web.archive.org/web/{ts}id_/{original}'


_by_digest = {}


def fetch_month(item, raw, refresh=False, max_tries=3):
    """Try the newest captures in the window until one parses as a whole-board listing.

    Captures whose Wayback content digest was already fetched are not downloaded again (identical bytes)."""
    tried = []
    for ts, original, kind, digest in item['options'][:max_tries]:
        url = snapshot_url(ts, original)
        digest = digest if isinstance(digest, str) else ''
        key = (item['ticker'], kind, digest)
        if digest and key in _by_digest:
            body = _by_digest[key]
        else:
            path = raw / 'snap' / item['ticker'] / f"{item['ats']}_{item['token']}_{ts}_{kind}.bin"
            status, body = http.cached(path, url, refresh, wayback=True)
            if status != 200 or not body:
                tried.append(f'{ts}:{kind}:http{status}'); continue
            if digest:
                _by_digest[key] = body
        counts = summarize(kind, body)
        if counts is None:
            tried.append(f'{ts}:{kind}:unparsed'); continue
        ident = bool(re.search(IDENTITY[item['ticker']], body.decode('utf-8', 'replace'), re.I))
        return dict(month=item['month'], ticker=item['ticker'], ats=item['ats'], token=item['token'], kind=kind,
                    snapshot_timestamp=ts, snapshot_url=url, source_url=original, sha256=http.sha(body),
                    board_title=board_name(kind, body), identity_match=ident, **counts, rejected_before='; '.join(tried))
    return dict(month=item['month'], ticker=item['ticker'], ats=item['ats'], token=item['token'], kind='', snapshot_timestamp='',
                snapshot_url='', source_url='', sha256='', board_title='', identity_match=False, total=None, rd=None, gtm=None,
                other=None, rejected_before='; '.join(tried))


def snapshots(root, workers=2, refresh=False, tickers=None):
    root = Path(root); raw = root / 'raw'
    cap = pd.read_csv(raw / 'captures.csv', dtype=str)
    if tickers:
        cap = cap[cap.ticker.isin(tickers)]
    items = select_candidates(cap)
    # A company whose captures cover fewer than MIN_MONTHS month-end windows cannot pass the build filter; skip the fetches.
    from .build import MIN_MONTHS
    months = pd.DataFrame([(i['ticker'], i['month']) for i in items], columns=['ticker', 'month']).drop_duplicates()
    enough = set(months.groupby('ticker').size().loc[lambda x: x >= MIN_MONTHS].index)
    order = months.groupby('ticker').size().to_dict()
    items = sorted([i for i in items if i['ticker'] in enough], key=lambda i: (-order[i['ticker']], i['ticker'], i['month']))
    print('board-months to fetch:', len(items), 'companies:', len(enough), flush=True)
    out = []
    done_path = raw / 'snapshot_rows.csv'
    with ThreadPoolExecutor(workers) as ex:
        for n, row in enumerate(ex.map(lambda it: fetch_month(it, raw, refresh), items)):  # resumable: bodies cached on disk
            out.append(row)
            if n % 50 == 0:
                print(n, row['ticker'], row['month'].date(), row['kind'], row['total'], flush=True)
                pd.DataFrame(out).to_csv(done_path, index=False)
    snaps = pd.DataFrame(out); snaps.to_csv(done_path, index=False)
    return snaps


# ---------------------------------------------------------------- market data
def yahoo(ticker, raw, refresh):
    start = int(datetime(2014, 1, 1, tzinfo=timezone.utc).timestamp())
    stop = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp())
    url = f'https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?period1={start}&period2={stop}&interval=1mo'
    status, blob = http.cached(raw / 'prices' / f'{ticker}.json', url, refresh)
    if status != 200:
        raise http.SourceError(f'Yahoo {ticker}: HTTP {status}')
    result = json.loads(blob)['chart']['result'][0]
    if 'timestamp' not in result:
        raise http.SourceError(f'Yahoo {ticker}: no observations')
    dates = pd.to_datetime(result['timestamp'], unit='s', utc=True).tz_localize(None).to_period('M').to_timestamp('M')
    p = pd.DataFrame({'date': dates, 'ticker': ticker, 'adjusted_close': result['indicators']['adjclose'][0]['adjclose']})
    p = p.dropna(); p = p[(p.date >= '2014-01-01') & (p.date <= LAST_MONTH)]
    p = p.drop_duplicates('date', keep='last')
    if p.empty or (p.adjusted_close <= 0).any():
        raise http.SourceError(f'Invalid actual prices: {ticker}')
    return p, dict(name=f'{ticker}_prices', url=url, sha256=http.sha(blob), rows=len(p))


def sec_ciks(raw, refresh):
    url = 'https://www.sec.gov/files/company_tickers.json'
    path = raw / 'sec' / 'company_tickers.json'
    if not path.exists() or refresh:
        import requests
        r = requests.get(url, headers={'User-Agent': SEC_UA}, timeout=60)
        if r.status_code != 200:
            raise http.SourceError(f'SEC ticker map HTTP {r.status_code} (set SEC_USER_AGENT="Name email")')
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(r.content)
    status, blob = 200, path.read_bytes()
    if status != 200:
        raise http.SourceError(f'SEC ticker map HTTP {status}')
    return {v['ticker']: int(v['cik_str']) for v in json.loads(blob).values()}, dict(name='sec_company_tickers', url=url, sha256=http.sha(blob))


def market(root, tickers, refresh=False, prices=True):
    want_prices = prices
    from real_research.download import company_quarters
    root = Path(root); raw = root / 'raw'; records = []; prices = []; quarters = []
    for t in ([*tickers, *BENCHMARKS] if want_prices else []):
        p, rec = yahoo(t, raw, refresh); prices.append(p); records.append(rec)
    import time
    ciks, rec = sec_ciks(raw, refresh); records.append(rec)
    for t in tickers:
        cik = ciks[t]
        url = f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json'
        path = raw / 'sec' / f'{t}.json'
        if not path.exists() or refresh:
            import requests
            r = requests.get(url, headers={'User-Agent': SEC_UA}, timeout=60)
            if r.status_code != 200 or not r.content:
                raise http.SourceError(f'SEC companyfacts {t}: HTTP {r.status_code} (SEC requires a contact address in SEC_USER_AGENT)')
            path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(r.content); time.sleep(.2)
        blob = path.read_bytes()
        q = company_quarters(blob, t); quarters.append(q)
        records.append(dict(name=f'{t}_sec', url=url, sha256=http.sha(blob), rows=len(q)))
    prices = pd.concat(prices).sort_values(['date', 'ticker']) if prices else None
    fund = pd.concat(quarters).sort_values(['period_end', 'ticker'])
    fund = fund[fund.period_end <= LAST_MONTH]
    return prices, fund, records


# ---------------------------------------------------------------- finalize
def finalize(root, snaps, prices, fund, records, universe_log):
    root = Path(root)
    snaps.to_csv(root / 'postings.csv', index=False)
    prices.to_csv(root / 'prices.csv', index=False)
    fund.to_csv(root / 'fundamentals.csv', index=False)
    universe_log.to_csv(root / 'universe_log.csv', index=False)
    raw = root / 'raw'
    manifest = dict(data_mode='historical', retrieved_at=datetime.now(timezone.utc).isoformat(),
                    first_month=FIRST_MONTH, analysis_end=LAST_MONTH, window_days=WINDOW_DAYS, min_total=MIN_TOTAL,
                    benchmarks=BENCHMARKS, universe=sorted(snaps.ticker.unique().tolist()),
                    wayback_cdx_queries=json.loads((raw / 'cdx_queries.json').read_text()),
                    market_sources=records,
                    snapshot_sources='postings.csv: one row per company-month with snapshot_url (Wayback id_ playback), '
                                     'source_url (original ATS URL) and sha256 of the archived body',
                    limitations=[
                        'Universe = surviving public software companies whose ATS board is parseable and archived; not a random or point-in-time index sample',
                        'Wayback captures are irregular; months without a whole-board capture inside the 31-day look-back window are missing, never filled',
                        'Companies that moved to Workday/own career sites or new ATS URLs drop out or change boards; growth is never computed across two different boards',
                        'Function buckets (R&D vs go-to-market) are keyword heuristics on titles/departments',
                        'Yahoo adjusted prices are latest-vintage approximations of total return; SEC first-report quarters as in v1'])
    manifest['normalized_hashes'] = {p.name: http.sha(p.read_bytes()) for p in sorted(root.glob('*.csv'))}
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2, default=str) + '\n')


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--data', default='data/firm'); a.add_argument('--stage', default='all')
    a.add_argument('--refresh', action='store_true'); a.add_argument('--workers', type=int, default=1)
    args = a.parse_args(); root = Path(args.data); (root / 'raw').mkdir(parents=True, exist_ok=True)
    if args.stage in ('discover', 'all'):
        discover(root, args.workers, args.refresh)
    if args.stage in ('snapshots', 'all'):
        snapshots(root, 1, args.refresh)
    if args.stage in ('finalize', 'all'):
        from .build import build
        build(root, args.refresh)


if __name__ == '__main__':
    main()
