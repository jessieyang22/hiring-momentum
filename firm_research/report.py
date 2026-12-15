"""Charts, markdown and PDF for the firm-level study (reuses v1's report tooling)."""
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from real_research.report import pdf, markdown

INK = '#17324D'; TEAL = '#007F82'; ORANGE = '#C8602B'; GREY = '#8A99A6'


def _fmt(x, pct=False, d=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return 'n/a'
    return f'{x * 100:.{d - 1 if d > 1 else 1}f}%' if pct else f'{x:.{d}f}'


def charts(out, r):
    plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 9})
    paths = {}
    # coverage
    cov = r['coverage'].notna().astype(float)
    cov = cov[cov.sum().sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(10, 5.3))
    ax.imshow(cov.T.to_numpy(), aspect='auto', cmap=matplotlib.colors.ListedColormap(['#F1F4F6', TEAL]), interpolation='nearest')
    ax.set_yticks(range(len(cov.columns))); ax.set_yticklabels(cov.columns, fontsize=6)
    idx = [i for i, d in enumerate(cov.index) if d.month == 1]
    ax.set_xticks(idx); ax.set_xticklabels([cov.index[i].year for i in idx])
    ax.set_title('Month-ends with a valid whole-board Wayback snapshot (teal) by company')
    fig.tight_layout(); paths['coverage'] = out / 'coverage.png'; fig.savefig(paths['coverage'], dpi=160); plt.close(fig)
    # names per month
    p = r['panel']; n = p.dropna(subset=['g3_total']).groupby('date').ticker.nunique()
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.bar(n.index, n.values, width=25, color=TEAL); ax.axhline(9, color=ORANGE, ls='--', lw=1)
    ax.text(n.index.min(), 9.3, 'minimum 9 names to trade (3 per side)', color=ORANGE, fontsize=8)
    ax.set_title('Companies with an observed 3-month posting growth, per month'); ax.set_ylabel('Companies')
    fig.tight_layout(); paths['names'] = out / 'names_per_month.png'; fig.savefig(paths['names'], dpi=160); plt.close(fig)
    # IC by horizon
    ic = r['ic']; sigs = ['g3_total', 'g6_total', 'g3_rd', 'g3_gtm']
    fig, ax = plt.subplots(figsize=(10, 4.6)); wbar = 0.2
    for k, s in enumerate(sigs):
        x = ic[ic.signal == s].sort_values('horizon_months')
        if x.empty:
            continue
        pos = np.arange(len(x)) + (k - 1.5) * wbar
        se = (x.mean_rank_ic / x.hac_t).abs()
        ax.bar(pos, x.mean_rank_ic, wbar, yerr=2 * se, capsize=2, label=s, color=[TEAL, INK, ORANGE, GREY][k])
    ax.axhline(0, color='black', lw=.6); ax.set_xticks(range(3)); ax.set_xticklabels(['next 1 month', 'next 3 months', 'next 6 months'])
    ax.set_ylabel('Mean monthly rank IC (bars: +/- 2 HAC s.e.)'); ax.legend(frameon=False, ncol=4)
    ax.set_title('Posting growth vs subsequent returns, cross-sectional rank IC')
    fig.tight_layout(); paths['ic'] = out / 'ic_by_horizon.png'; fig.savefig(paths['ic'], dpi=160); plt.close(fig)
    # equity curves
    fig, ax = plt.subplots(figsize=(10, 5)); led = r['ledgers']
    first = r['books']['hedged_beta_igv'].date.min()
    for name, c in (('hedged_beta_igv', TEAL), ('unhedged_dollar_neutral', ORANGE), ('hedged_beta_qqq', GREY)):
        x = led[name].loc[first:].net_return; ax.plot(x.index, (1 + x).cumprod(), label=name.replace('_', ' '), color=c)
    ov = r['ov_ledgers']['overlay_squeeze_notional_iv1'].loc[first:].net_return
    ax.plot(ov.index, (1 + ov).cumprod(), label='hedged + put spreads on squeeze-prone shorts (model)', color=INK, ls='--')
    ax.axhline(1, color='black', lw=.5); ax.set_ylabel('Compounded NAV after modeled costs'); ax.legend(frameon=False, fontsize=8)
    ax.set_title('Long top / short bottom tercile of 3-month posting growth')
    fig.tight_layout(); paths['equity'] = out / 'equity_curves.png'; fig.savefig(paths['equity'], dpi=160); plt.close(fig)
    # short-side tail
    legs = r['legs']; g = legs[(legs.scope == 'squeeze') & (legs.iv_multiplier == 1.0)]
    worst = g.sort_values('stock_short_return').head(15)
    fig, ax = plt.subplots(figsize=(10, 4.8)); pos = np.arange(len(worst))
    ax.bar(pos - .2, worst.stock_short_return, .4, color=ORANGE, label='stock short')
    ax.bar(pos + .2, worst.put_spread_return_per_notional, .4, color=TEAL, label='1-month 100/80 put spread (Black-Scholes, realized-vol input)')
    ax.set_xticks(pos); ax.set_xticklabels([f"{t}\n{d:%b %y}" for t, d in zip(worst.ticker, pd.to_datetime(worst.date))], fontsize=7)
    ax.axhline(0, color='black', lw=.6); ax.set_ylabel('Return per $1 of short notional'); ax.legend(frameon=False, fontsize=8)
    ax.set_title('Fifteen worst squeeze-prone short positions: stock short vs modeled put spread')
    fig.tight_layout(); paths['tail'] = out / 'short_side_tail.png'; fig.savefig(paths['tail'], dpi=160); plt.close(fig)
    return paths


def table(df, cols, rename=None, pct=(), d=3):
    t = df[cols].copy()
    for c in cols:
        if c in pct:
            t[c] = t[c].map(lambda v: f'{v * 100:.1f}%' if pd.notna(v) else 'n/a')
        elif pd.api.types.is_float_dtype(t[c]):
            t[c] = t[c].map(lambda v: f'{v:.{d}f}' if pd.notna(v) else 'n/a')
    return t.rename(columns=rename or {})


def report(out, audit, r):
    from .narrative import pages
    paths = charts(Path(out), r)
    pg = pages(audit, r, paths, table)
    title = 'Firm-Level Hiring and SaaS Stocks'
    sub = 'Version 2: archived ATS job boards per company | Wayback + Yahoo + SEC | retrospective study'
    pdf(Path(out) / 'firm_research.pdf', title, sub, pg, 'historical')
    markdown(Path(out) / 'firm_research.md', title, pg)
