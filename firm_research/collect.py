"""Forward collector: today's live ATS board for every mapped company, dated, hashed, appended.

This is what makes a vintage-correct prospective test possible: each run stores
exactly what the public job board showed on that date, so a later evaluation
never depends on what the Wayback Machine happened to archive or on revisions.

Run monthly (ideally on the last business day, before 20:00 UTC):
    python -m firm_research.collect
Output: data/firm/forward/<YYYY-MM-DD>.csv (+ raw bodies under data/firm/raw/forward/, gitignored)
"""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import http
from .parse import summarize
from .universe import CANDIDATES, IDENTITY

LIVE = {
    'greenhouse': ('https://boards-api.greenhouse.io/v1/boards/{t}/departments', 'gh_api_departments'),
    'lever': ('https://api.lever.co/v0/postings/{t}?mode=json', 'lever_api'),
    'ashby': ('https://api.ashbyhq.com/posting-api/job-board/{t}', 'ashby_api'),
}


def collect(root='data/firm', tickers=None):
    root = Path(root); now = datetime.now(timezone.utc); day = now.strftime('%Y-%m-%d')
    raw = root / 'raw' / 'forward' / day; raw.mkdir(parents=True, exist_ok=True)
    rows = []
    for t, (_, maps) in CANDIDATES.items():
        if tickers and t not in tickers:
            continue
        for ats, tok in maps:
            url, kind = LIVE[ats]; url = url.format(t=tok)
            status, body = http.fetch(url, timeout=60)          # network failure raises; 404 = board not on this ATS
            row = dict(collected_at_utc=now.isoformat(timespec='seconds'), ticker=t, ats=ats, token=tok, url=url, http_status=status)
            if status == 200 and body:
                (raw / f'{t}_{ats}_{tok}.json').write_bytes(body)
                counts = summarize(kind, body)
                ident = bool(re.search(IDENTITY[t], body.decode('utf-8', 'replace'), re.I))
                row.update(sha256=http.sha(body), identity_match=ident, **(counts or dict(total=None, rd=None, gtm=None, other=None)))
            rows.append(row)
    df = pd.DataFrame(rows)
    live = df[(df.http_status == 200) & df.total.notna() & (df.total > 0) & df.identity_match.astype(bool)]
    out = root / 'forward'; out.mkdir(parents=True, exist_ok=True)
    live.to_csv(out / f'{day}.csv', index=False)
    df.to_csv(root / 'raw' / 'forward' / f'{day}_all_attempts.csv', index=False)
    manifest_path = out / 'manifest.json'
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {'runs': []}
    manifest['runs'] = [r for r in manifest['runs'] if r['date'] != day] + [dict(
        date=day, collected_at_utc=now.isoformat(timespec='seconds'), boards=len(live), companies=int(live.ticker.nunique()),
        attempts=len(df), csv_sha256=http.sha((out / f'{day}.csv').read_bytes()))]
    manifest['note'] = ('Live public ATS API pulls. Each dated CSV is what the board showed at collection time; '
                        'never edited afterwards. A company can appear on more than one board; analysis must pick one board per company '
                        'and never compute growth across boards.')
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n')
    print(f'{day}: {len(live)} live boards for {live.ticker.nunique()} companies ({len(df)} attempts)')
    return live


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--data', default='data/firm'); a.add_argument('--tickers', nargs='*')
    x = a.parse_args(); collect(x.data, x.tickers)
