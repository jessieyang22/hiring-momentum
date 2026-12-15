"""Turn one archived/current job-board body into a list of postings (title, department).

Parsers return None when the body is not a recognizable full listing (redirect
stub, error page, JS shell without data). None is "missing", never zero.
"""
import html
import json
import re

GTM_TITLE = re.compile(r'\b(account executive|account manager|account director|sales|solutions? engineer|solutions? consultant|'
                       r'presales|pre-sales|business development|bdr|sdr|marketing|demand gen|partner|alliances?|channel|'
                       r'customer success|csm|revenue|growth marketing|field|enterprise account|commercial|go[- ]to[- ]market|gtm|'
                       r'renewals?|inside sales|value engineer|evangelist|brand|communications|public relations|events?)\b', re.I)
GTM_DEPT = re.compile(r'\b(sales|marketing|go[- ]to[- ]market|gtm|customer success|business development|partner|alliances|'
                      r'revenue|field|commercial|account management|channel|growth)\b', re.I)
RD_TEXT = re.compile(r'\b(engineer|engineering|developer|software|sre|site reliability|devops|r ?& ?d|research|scientist|'
                     r'product manag\w*|product design\w*|designer|ux|machine learning|ml|ai|data|architect|security|'
                     r'qa|quality assurance|test|infrastructure|platform|firmware|technical program|technology|development)\b', re.I)


def classify(title, department=''):
    """Heuristic function bucket: 'gtm' (sales/go-to-market), 'rd' (engineering/R&D/product) or 'other'.

    Title GTM words win first so a 'Sales Engineer' in an Engineering department
    counts as go-to-market; then department; then R&D words in title or department.
    """
    title = title or ''; department = department or ''
    if GTM_TITLE.search(title):
        return 'gtm'
    if department and GTM_DEPT.search(department) and not RD_TEXT.search(title):
        return 'gtm'
    if RD_TEXT.search(title) or (department and RD_TEXT.search(department)):
        return 'rd'
    return 'other'


def _text(s):
    return html.unescape(re.sub(r'<[^>]+>', ' ', s or '')).strip()


def _json(body):
    try:
        return json.loads(body.decode('utf-8', 'replace'))
    except (ValueError, UnicodeDecodeError):
        return None


def greenhouse_jobs(body):
    d = _json(body)
    if not isinstance(d, dict) or not isinstance(d.get('jobs'), list):
        return None
    out = []
    for j in d['jobs']:
        dept = ', '.join(x.get('name', '') for x in (j.get('departments') or []) if isinstance(x, dict))
        out.append((j.get('id'), j.get('title', ''), dept))
    return out


def greenhouse_departments(body):
    d = _json(body)
    if not isinstance(d, dict) or not isinstance(d.get('departments'), list):
        return None
    seen = {}

    def walk(nodes):
        for n in nodes:
            for j in n.get('jobs') or []:
                seen.setdefault(j.get('id'), (j.get('id'), j.get('title', ''), n.get('name', '')))
            walk(n.get('children') or [])
    walk(d['departments'])
    return list(seen.values())


def greenhouse_html(body):
    s = body.decode('utf-8', 'replace')
    if 'class="opening"' not in s and "class='opening'" not in s:
        # Page with no openings: only trust it when it is clearly a board page saying so.
        return None
    out = []; dept = ''
    for m in re.finditer(r'<h[23][^>]*id="(\d+)"[^>]*>(.*?)</h[23]>|<div class="opening"[^>]*>(.*?)</div>', s, re.S):
        if m.group(1):
            dept = _text(m.group(2))
        else:
            inner = m.group(3)
            a = re.search(r'<a[^>]*href="([^"]*)"[^>]*>(.*?)</a>', inner, re.S)
            if not a:
                continue
            jid = re.search(r'(\d{5,})', a.group(1))
            out.append((jid.group(1) if jid else a.group(1), _text(a.group(2)), dept))
    # The same opening may appear under several departments; count unique ids.
    uniq = {}
    for r in out:
        uniq.setdefault(r[0], r)
    return list(uniq.values())


def greenhouse_job_boards_meta(body):
    """New job-boards.greenhouse.io pages embed Remix JSON: "jobPosts": {count, page, total, total_pages, data}."""
    s = body.decode('utf-8', 'replace')
    i = s.find('"jobPosts":')
    if i < 0:
        return None
    try:
        d, _ = json.JSONDecoder().raw_decode(s[i + len('"jobPosts":'):])
    except ValueError:
        return None
    if not isinstance(d, dict) or not isinstance(d.get('data'), list) or not isinstance(d.get('total'), int):
        return None
    return d


def greenhouse_job_boards(body):
    """Postings list only when page 1 holds the whole board; otherwise None (use summarize for the total)."""
    d = greenhouse_job_boards_meta(body)
    if d is None or d.get('total_pages', 1) != 1 or len(d['data']) != d['total']:
        return None
    return [(p.get('id'), p.get('title', ''), (p.get('department') or {}).get('name', '') if isinstance(p.get('department'), dict) else '')
            for p in d['data']]


def lever_html(body):
    s = body.decode('utf-8', 'replace')
    if 'posting-title' not in s and 'postings-wrapper' not in s:
        return None
    out = []
    for m in re.finditer(r'<div class="posting"[^>]*data-qa-posting-id="([^"]+)"[^>]*>(.*?)(?=<div class="posting"|<div class="postings-group|</body>)', s, re.S):
        title = re.search(r'data-qa="posting-name"[^>]*>(.*?)</h5>', m.group(2), re.S)
        team = re.search(r'sort-by-team[^>]*>(.*?)</span>', m.group(2), re.S)
        out.append((m.group(1), _text(title.group(1)) if title else '', _text(team.group(1)) if team else ''))
    if not out:
        # Older markup without data-qa-posting-id
        for m in re.finditer(r'<a class="posting-title" href="([^"]+)">(.*?)</a>', s, re.S):
            title = re.search(r'<h5[^>]*>(.*?)</h5>', m.group(2), re.S)
            team = re.search(r'sort-by-team[^>]*>(.*?)</span>', m.group(2), re.S)
            out.append((m.group(1), _text(title.group(1)) if title else '', _text(team.group(1)) if team else ''))
    uniq = {}
    for r in out:
        uniq.setdefault(r[0], r)
    return list(uniq.values()) if uniq else None


def lever_api(body):
    d = _json(body)
    if not isinstance(d, list):
        return None
    out = []
    for p in d:
        if not isinstance(p, dict):
            return None
        c = p.get('categories') or {}
        dept = ' | '.join(x for x in [c.get('department'), c.get('team')] if x)
        out.append((p.get('id'), p.get('text', ''), dept))
    return out


def ashby_api(body):
    d = _json(body)
    if not isinstance(d, dict) or not isinstance(d.get('jobs'), list):
        return None
    return [(j.get('id'), j.get('title', ''), ' | '.join(x for x in [j.get('department'), j.get('team')] if x)) for j in d['jobs']
            if j.get('isListed', True)]


def ashby_html(body):
    s = body.decode('utf-8', 'replace')
    i = s.find('window.__appData')
    if i < 0:
        return None
    try:
        d, _ = json.JSONDecoder().raw_decode(s[s.index('{', i):])
    except ValueError:
        return None
    board = d.get('jobBoard') or {}
    posts = board.get('jobPostings')
    if not isinstance(posts, list):
        return None
    teams = {t.get('id'): t.get('name', '') for t in board.get('teams') or [] if isinstance(t, dict)}
    return [(p.get('id'), p.get('title', ''), ' | '.join(x for x in [p.get('departmentName'), p.get('teamName') or teams.get(p.get('teamId'))] if x))
            for p in posts]


PARSERS = {'gh_html': greenhouse_html, 'gh_embed': greenhouse_html, 'gh_api_jobs': greenhouse_jobs,
           'gh_api_departments': greenhouse_departments, 'gh_job_boards': greenhouse_job_boards,
           'lever_html': lever_html, 'lever_api': lever_api, 'ashby_html': ashby_html, 'ashby_api': ashby_api}


def summarize(kind, body):
    """Return dict(total, rd, gtm, other) or None if the body is not a full listing.

    Paginated job-boards.greenhouse.io pages report the board-wide total but list only page 1: the total is
    kept and the function split is left missing (None), never estimated from the partial page."""
    if kind == 'gh_job_boards':
        d = greenhouse_job_boards_meta(body)
        if d is not None and (d.get('total_pages', 1) != 1 or len(d['data']) != d['total']):
            return dict(total=d['total'], rd=None, gtm=None, other=None)
    posts = PARSERS[kind](body)
    if posts is None:
        return None
    counts = dict(total=len(posts), rd=0, gtm=0, other=0)
    for _, title, dept in posts:
        counts[classify(title, dept)] += 1
    return counts


def board_name(kind, body):
    """Best-effort company name shown on the board, for identity verification."""
    s = body[:200000].decode('utf-8', 'replace')
    for rx in [r'<title>(.*?)</title>', r'"name":"([^"]+)","publicWebsite"', r'og:title" content="([^"]+)"']:
        m = re.search(rx, s, re.S | re.I)
        if m:
            return _text(m.group(1))[:120]
    return ''
