"""Polite HTTP layer: cached raw bodies, Wayback rate limiting, back-off, hard failure.

Nothing here ever substitutes data. A request that cannot be completed raises
SourceError (or WaybackBlocked when the Archive keeps refusing us), so the
caller stops and reports instead of silently continuing with gaps.
"""
import gzip
import hashlib
import json
import ssl
import threading
import time
import urllib.parse
from pathlib import Path

USER_AGENT = 'hiring-momentum-research/0.3 (+https://github.com/jessieyang22/hiring-momentum)'
WAYBACK_PAUSE = 7.0      # seconds between any two Wayback requests (the Archive firewalls clients that go faster)
MAX_BACKOFF = 4          # consecutive 429/503 responses tolerated before stopping


class SourceError(RuntimeError):
    pass


class WaybackBlocked(SourceError):
    pass


def _context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:  # pragma: no cover - system store
        return ssl.create_default_context()


_CTX = _context()
_last = [0.0]
_lock = threading.Lock()


def maybe_gunzip(body: bytes) -> bytes:
    """Wayback id_ playback returns the original bytes, which are sometimes gzip."""
    while body[:2] == b'\x1f\x8b':
        body = gzip.decompress(body)
    return body


def fetch(url, timeout=90, wayback=False, allow=(200,)):  # noqa: ARG001 (kept for call compatibility)
    """Return (status, body). Raises SourceError on network failure, WaybackBlocked on repeated throttling."""
    import requests
    backoff = 30; net_fail = 0; throttled = 0
    while True:
        if wayback:
            with _lock:  # global spacing across threads: at most one Wayback request per WAYBACK_PAUSE
                wait = WAYBACK_PAUSE - (time.time() - _last[0])
                if wait > 0:
                    time.sleep(wait)
                _last[0] = time.time()
        try:
            r = requests.get(url, headers={'User-Agent': USER_AGENT}, timeout=timeout)
        except requests.RequestException as e:
            net_fail += 1
            if net_fail > 6:
                raise SourceError(f'Network failure {url}: {e}')
            time.sleep(10 * 2 ** (net_fail - 1))     # 10, 20, 40, 80, 160, 320 s
            continue
        if r.status_code in (429, 503, 502, 504) and (wayback or 'yahoo' in url):
            throttled += 1
            if throttled > MAX_BACKOFF:
                raise WaybackBlocked(f'Source kept refusing ({r.status_code}) {url}')
            print(f'  [{r.status_code}] backing off {backoff}s: {url[:90]}', flush=True)
            time.sleep(backoff); backoff *= 2
            continue
        if r.status_code != 200:
            return r.status_code, b''
        return 200, maybe_gunzip(r.content)


def cached(path: Path, url, refresh=False, **kw):
    """Fetch once, keep the raw body on disk (gitignored)."""
    path = Path(path)
    if path.exists() and not refresh:
        return 200, path.read_bytes()
    status, body = fetch(url, **kw)
    if status == 200 and body:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + '.tmp'); tmp.write_bytes(body); tmp.replace(path)
    return status, body


def sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def cdx(url, raw_dir: Path, refresh=False):
    """List 200-status Wayback captures of one URL (exact match after Wayback canonicalization)."""
    params = dict(url=url, output='json', fl='timestamp,original,statuscode,digest,length', filter='statuscode:200')
    q = 'https://web.archive.org/cdx/search/cdx?' + urllib.parse.urlencode(params)
    key = hashlib.sha1(q.encode()).hexdigest()[:16]
    status, body = cached(Path(raw_dir) / 'cdx' / f'{key}.json', q, refresh, wayback=True)
    if status != 200:
        raise SourceError(f'CDX status {status}: {q}')
    rows = json.loads(body) if body.strip() else []
    return q, [dict(zip(rows[0], r)) for r in rows[1:]] if rows else []
