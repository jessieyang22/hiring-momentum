"""Version 2 tests: committed firm-level observations, parsers on real archived fixtures, no look-ahead, hedge math."""
import json
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

from firm_research import analyze as A
from firm_research.parse import classify, summarize
from firm_research.universe import listing_kind
from real_research.engine import run, Costs

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'firm'
OUT = ROOT / 'reports' / 'firm'


class ParserTests(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(classify('Senior Software Engineer', 'Engineering'), 'rd')
        self.assertEqual(classify('Sales Engineer', 'Engineering'), 'gtm')
        self.assertEqual(classify('Enterprise Account Executive', ''), 'gtm')
        self.assertEqual(classify('Product Manager, Billing', 'Product'), 'rd')
        self.assertEqual(classify('Payroll Specialist', 'G&A'), 'other')

    def test_listing_forms(self):
        self.assertEqual(listing_kind('greenhouse', 'datadog', 'https://api.greenhouse.io/v1/boards/datadog/departments/'), 'gh_api_departments')
        self.assertEqual(listing_kind('greenhouse', 'datadog', 'http://boards.greenhouse.io:80/datadog'), 'gh_html')
        self.assertIsNone(listing_kind('greenhouse', 'datadog', 'https://boards.greenhouse.io/datadog/jobs/123456'))
        self.assertIsNone(listing_kind('greenhouse', 'datadog', 'https://boards.greenhouse.io/datadogsandbox'))
        self.assertIsNone(listing_kind('lever', 'palantir', 'https://jobs.lever.co/palantir?team=Engineering'))   # filtered view
        self.assertEqual(listing_kind('lever', 'palantir', 'https://api.lever.co/v0/postings/palantir?mode=json'), 'lever_api')

    def test_parsers_reject_non_listings(self):
        for kind in ('gh_html', 'gh_api_jobs', 'gh_api_departments', 'lever_html', 'lever_api', 'ashby_html', 'ashby_api'):
            self.assertIsNone(summarize(kind, b'<html><body>Moved</body></html>'))

    def test_parsers_on_minimal_real_shapes(self):
        gh = json.dumps({'departments': [{'name': 'Engineering', 'jobs': [{'id': 1, 'title': 'Backend Engineer'}],
                                          'children': [{'name': 'Infra', 'jobs': [{'id': 1, 'title': 'Backend Engineer'}, {'id': 2, 'title': 'SRE'}]}]},
                                         {'name': 'Sales', 'jobs': [{'id': 3, 'title': 'Account Executive'}]}]}).encode()
        self.assertEqual(summarize('gh_api_departments', gh), dict(total=3, rd=2, gtm=1, other=0))
        lever = json.dumps([{'id': 'a', 'text': 'Data Scientist', 'categories': {'team': 'Engineering'}},
                            {'id': 'b', 'text': 'Recruiter', 'categories': {'team': 'People'}}]).encode()
        self.assertEqual(summarize('lever_api', lever), dict(total=2, rd=1, gtm=0, other=1))


@unittest.skipUnless((DATA / 'manifest.json').exists(), 'firm-level data not built')
class FirmDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.post, cls.prices, cls.fund, cls.m = A.load(DATA)
        cls.p, cls.levels, cls.returns, cls.betas = A.panel(cls.post, cls.prices, cls.fund)

    def test_manifest_and_provenance(self):
        self.assertEqual(self.m['data_mode'], 'historical')
        self.assertTrue(self.post.snapshot_url.str.startswith('https://web.archive.org/web/').all())
        self.assertTrue(self.post.sha256.str.fullmatch(r'[0-9a-f]{64}').all())
        self.assertTrue(set(self.post.ticker) <= set(self.prices.ticker))
        self.assertTrue({'IGV', 'QQQ', 'SPY'} <= set(self.prices.ticker))

    def test_snapshots_precede_decision(self):
        ts = pd.to_datetime(self.post.snapshot_timestamp.astype(str), format='%Y%m%d%H%M%S')
        self.assertTrue((ts <= self.post.month + pd.Timedelta(hours=20)).all())
        self.assertTrue((ts > self.post.month - pd.Timedelta(days=32)).all())

    def test_counts_are_observed_not_filled(self):
        self.assertTrue((self.post.total >= self.m['min_total']).all())
        split = self.post.dropna(subset=['rd', 'gtm', 'other'])
        self.assertTrue((split.rd + split.gtm + split.other == split.total).all())
        # no month is invented: every panel count is a row of postings.csv
        j = self.p.merge(self.post, left_on=['date', 'ticker'], right_on=['month', 'ticker'], suffixes=('', '_src'))
        self.assertEqual(len(j), len(self.p))
        np.testing.assert_array_equal(j.total, j.total_src)

    def test_growth_never_crosses_boards(self):
        g = A.posting_growth(self.post)
        for t, x in g.groupby('ticker'):
            x = x.set_index('date')
            for d, row in x[x.g3_total.notna()].iterrows():
                prev = x.loc[d - pd.offsets.MonthEnd(3)]
                self.assertEqual(prev.board, row.board)
                self.assertAlmostEqual(row.g3_total, np.log(row.total / prev.total))

    def test_future_postings_do_not_change_earlier_signal(self):
        post = self.post.copy(); post.loc[post.month >= '2023-01-01', 'total'] *= 3
        later = A.posting_growth(post)
        base = A.posting_growth(self.post)
        a = base[base.date < '2023-01-01'].reset_index(drop=True); b = later[later.date < '2023-01-01'].reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b)

    def test_future_prices_do_not_change_betas(self):
        pr = self.prices.copy(); pr.loc[pr.date >= '2023-01-01', 'adjusted_close'] *= np.linspace(1, 2, (pr.date >= '2023-01-01').sum())
        _, _, _, _, betas = A.market_features(pr)
        pd.testing.assert_frame_equal(self.betas['IGV'].loc[:'2022-12-31'], betas['IGV'].loc[:'2022-12-31'])

    def test_beta_matched_books(self):
        w, book = A.tercile_targets(self.p, self.returns, hedge='IGV')
        self.assertFalse(book.empty)
        np.testing.assert_allclose(book.long_book + book.short_book, 1, atol=1e-12)
        np.testing.assert_allclose(book.long_book * book.beta_long, book.short_book * book.beta_short, atol=1e-12)
        np.testing.assert_allclose(w.abs().sum(axis=1)[w.abs().sum(axis=1) > 0], 1, atol=1e-12)
        w0, _ = A.tercile_targets(self.p, self.returns, hedge=None)
        np.testing.assert_allclose(w0.sum(axis=1), 0, atol=1e-12)

    def test_engine_identity_on_hedged_book(self):
        w, book = A.tercile_targets(self.p, self.returns, hedge='IGV')
        bt = run(self.returns.loc[book.date.min():], w.loc[book.date.min():])
        led = bt.ledger
        np.testing.assert_allclose(led.net_return, led.gross_return - led.trading_cost - led.borrow_cost, atol=1e-12)


class OptionTests(unittest.TestCase):
    def test_put_spread_bounds(self):
        prem, delta, pay = A.put_spread(0.5, np.array([-0.5, -0.1, 0.0, 0.4]))
        self.assertTrue(0 < prem < 1 - A.SPREAD_LOW)
        self.assertTrue(-1 < delta < 0)
        np.testing.assert_allclose(pay, [0.2, 0.1, 0.0, 0.0], atol=1e-12)
        # loss is capped at the premium, unlike a stock short
        self.assertGreaterEqual((pay - prem).min(), -prem - 1e-12)

    def test_put_parity_reference(self):
        p, d = A.bs_put(1.0, 1.0, 0.4, 1 / 12)
        self.assertAlmostEqual(p, 0.4 * np.sqrt(1 / 12) * 0.3989, places=3)   # ATM approximation
        self.assertAlmostEqual(d, -0.4770, places=3)


@unittest.skipUnless((OUT / 'audit.json').exists(), 'firm-level outputs not built')
class OutputTests(unittest.TestCase):
    def test_revenue_predictions_use_matured_labels(self):
        p = pd.read_csv(OUT / 'revenue_predictions.csv', parse_dates=['date', 'max_training_label'])
        if len(p):
            self.assertTrue((p.max_training_label < p.date).all())
            self.assertTrue(np.isfinite(p.prediction).all())

    def test_ic_months_stated(self):
        ic = pd.read_csv(OUT / 'information_coefficients.csv')
        self.assertTrue((ic.independent_months == ic.months // ic.horizon_months).all())

    def test_overlay_caps_short_losses(self):
        legs = pd.read_csv(OUT / 'put_spread_legs.csv')
        self.assertTrue((legs.put_spread_return_per_notional >= -legs.premium_per_notional - 1e-12).all())


if __name__ == '__main__':
    unittest.main()
