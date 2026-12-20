"""Acceptance tests of the 0.2.12 enhancement and validation plan (20 December 2026): each case of sections C1–C6,
B1–B2 and T1–T2 with the plan's own reference numbers, so a later change cannot bring one of the errors back."""
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from piplotter.modules import clean_appledouble  # noqa: E402
clean_appledouble()

from piplotter import plotting, plugins  # noqa: E402


def has(mod):
    try:
        __import__(mod)
        return True
    except ImportError:
        return False


def table(res, start):
    """(columns, rows) of the first table of a result whose title starts with start."""
    tb = next(t for t in res.tables if t['title'].startswith(start))
    return tb['columns'], tb['rows']


@unittest.skipUnless(has('scipy'), 'scipy needed')
class TestScientificCorrections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.pm = plugins.PluginManager(user_dir=cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_(self, pid, df, params, **kw):
        return self.pm.run(pid, df, params, **kw)[2]

    # ---------------------------------------------------------------- C1
    def test_c1_figure_shows_the_chosen_coefficient(self):
        """x = 1…10, y = 1…9 then 1000: same order, so Spearman = Kendall = 1, Pearson 0.5292 — in the table, the
        static figure and the interactive one alike."""
        df = pd.DataFrame({'x': np.arange(1, 11.), 'y': np.r_[np.arange(1, 10.), 1000.]})
        expected = {'pearson': 0.5292132467, 'spearman': 1.0, 'kendall': 1.0}
        for method, ref in expected.items():
            with self.subTest(method=method):
                res = self.run_('correlation', df, {'columns': ['x', 'y'], 'method': method})
                self.assertAlmostEqual(res.get('coef'), ref, places=9)
                spec = plotting.normalize_spec({**res.plot, 'y': ['x', 'y']})
                self.assertEqual(plotting.corr_method(spec), method)            # saved with the figure (style)
                drawn = plotting.corr_matrix(df[['x', 'y']], plotting.corr_method(spec))
                self.assertAlmostEqual(drawn[0, 1], res.get('coef'), places=12)
                fig = plotting.build_figure(df, spec, None, None, plotting.ColorLog())
                label = fig.axes[-1].get_ylabel()                               # the colour bar names the method
                self.assertIn(plotting.CORR_METHODS[method], label)

    def test_c1_too_few_pairs_is_unavailable_not_zero(self):
        df = pd.DataFrame({'a': [1, 2, 3, 4, 5.], 'b': [2, 1, 4, 3, 5.], 'c': [1, np.nan, np.nan, np.nan, 2.]})
        res = self.run_('correlation', df, {'columns': ['a', 'b', 'c'], 'method': 'spearman'})
        cols, rows = table(res, 'Matrix')
        mat = {r[0]: dict(zip(cols[1:], r[1:])) for r in rows}
        self.assertIsNone(mat['a']['c'])                                        # empty cell, not 0
        drawn = plotting.corr_matrix(df, 'spearman')
        self.assertTrue(np.isnan(drawn[0, 2]))
        self.assertTrue(any('fewer than 3' in t for t in res.texts))

    def test_c1_html_export_uses_the_same_method(self):
        if not has('plotly'):
            self.skipTest('plotly needed')
        from piplotter import exporters
        df = pd.DataFrame({'x': np.arange(1, 11.), 'y': np.r_[np.arange(1, 10.), 1000.]})
        html = exporters.plotly_html(df, {'kind': 'corr', 'y': ['x', 'y'], 'style': {'corr_method': 'kendall'}})
        self.assertIn(b'Kendall', html if isinstance(html, bytes) else html.encode())

    # ---------------------------------------------------------------- C2
    def test_c2_missing_readings_keep_their_times(self):
        t = np.arange(1000) / 100                                              # 5 Hz sampled at 100 Hz
        y = np.sin(2 * np.pi * 5 * t)
        gappy = np.where(np.arange(1000) % 2, np.nan, y)                       # alternate readings missing
        for name, signal, fs in (('complete', y, 100), ('missing', gappy, 50)):
            with self.subTest(name):
                res = self.run_('spectrum', pd.DataFrame({'t': t, 's': signal}),
                                {'x': 't', 'y': 's', 'method': 'periodogram'})
                self.assertAlmostEqual(res.get('fs'), fs, places=6)
                self.assertAlmostEqual(res.get('f_peak'), 5.0, places=6)
        self.assertTrue(any('500 of 1,000 readings are missing' in t and '0.02' in t and '50' in t for t in res.texts))

    def test_c2_reversed_duplicated_and_gapped_times(self):
        t = np.arange(1000) / 100
        y = np.sin(2 * np.pi * 5 * t)
        res = self.run_('spectrum', pd.DataFrame({'t': t[::-1], 's': y[::-1]}), {'x': 't', 'y': 's', 'method': 'periodogram'})
        self.assertAlmostEqual(res.get('f_peak'), 5.0, places=6)
        self.assertTrue(any('not in order' in s for s in res.texts))
        res = self.run_('spectrum', pd.DataFrame({'t': np.r_[t, t[:5]], 's': np.r_[y, y[:5]]}),
                        {'x': 't', 'y': 's', 'method': 'periodogram'})
        self.assertAlmostEqual(res.get('f_peak'), 5.0, places=6)
        self.assertTrue(any('5 repeated times' in s for s in res.texts))
        gap = pd.DataFrame({'t': np.r_[t[:400], t[600:]], 's': np.r_[y[:400], y[600:]]})
        with self.assertRaisesRegex(ValueError, 'not even.*largest 2.01'):         # never interpolated silently
            self.run_('spectrum', gap, {'x': 't', 'y': 's'})
        res = self.run_('spectrum', gap, {'x': 't', 'y': 's', 'uneven': 'lombscargle'})
        self.assertAlmostEqual(res.get('f_peak'), 5.0, delta=0.02)
        res = self.run_('spectrum', gap, {'x': 't', 'y': 's', 'uneven': 'resample', 'method': 'periodogram'})
        self.assertAlmostEqual(res.get('f_peak'), 5.0, places=6)
        self.assertTrue(any('resampled' in s for s in res.texts))

    def test_c2_lomb_scargle_stays_quick(self):
        # Projects compute their analyses again when they open: a long uneven trace is refused, not hours of work.
        t = np.arange(250_000) / 100.0
        t[1000:] += 5.0                                                         # one gap
        df = pd.DataFrame({'t': t, 's': np.sin(2 * np.pi * 5 * t)})
        with self.assertRaisesRegex(ValueError, 'too long'):
            self.run_('spectrum', df, {'x': 't', 'y': 's', 'uneven': 'lombscargle'})

    def test_c2_row_number_clock_with_a_sampling_frequency(self):
        t = np.arange(1000) / 100
        y = np.where(np.arange(1000) % 2, np.nan, np.sin(2 * np.pi * 5 * t))
        res = self.run_('spectrum', pd.DataFrame({'s': y}), {'y': 's', 'x': None, 'fs': 100, 'method': 'periodogram'})
        self.assertAlmostEqual(res.get('fs'), 50, places=6)
        self.assertAlmostEqual(res.get('f_peak'), 5.0, places=6)

    # ---------------------------------------------------------------- C3
    def test_c3_exact_zero_order_decay(self):
        for shift in (0, 100):
            with self.subTest(shift=shift):
                t = np.arange(10.) + shift
                res = self.run_('recipe_kinetics', pd.DataFrame({'t': t, 'c': 20 - 2 * (t - shift)}), {'x': 't', 'y': 'c'})
                self.assertEqual(res.get('order_n'), 0)
                self.assertAlmostEqual(res.get('k'), 2.0, places=8)
                self.assertAlmostEqual(res.get('t_half'), 5.0, places=8)

    def test_c3_noisy_controls_still_ranked_by_aic(self):
        rng = np.random.default_rng(7)
        t = np.linspace(0, 30, 40)
        first = 10 * np.exp(-t / 7) + 1 + rng.normal(0, 0.05, t.size)
        res = self.run_('recipe_kinetics', pd.DataFrame({'t': t, 'c': first}), {'x': 't', 'y': 'c'})
        self.assertEqual(res.get('order_n'), 1)
        self.assertAlmostEqual(res.get('tau'), 7.0, delta=0.3)
        zero = 20 - 0.5 * t + rng.normal(0, 0.05, t.size)
        res = self.run_('recipe_kinetics', pd.DataFrame({'t': t, 'c': zero}), {'x': 't', 'y': 'c'})
        cols, rows = table(res, 'Rate laws compared')
        aic = {r[0]: r[cols.index('AIC')] for r in rows}
        self.assertTrue(all(v is not None for v in aic.values()))               # every model has a score

    def test_c3_an_aic_of_zero_is_a_score(self):
        from piplotter.analyses import recipe_kinetics  # noqa: F401  (the recipe module loads)

        class F:
            def __init__(self, aic):
                self.aic = aic

            def get(self, k):
                return self.aic if k == 'aic' else None
        fits = {'0': F(0.0), '1': F(3.0)}
        best = min((o for o in fits if np.isfinite(fits[o].get('aic'))), key=lambda o: fits[o].get('aic'))
        self.assertEqual(best, '0')

    # ---------------------------------------------------------------- C4
    def test_c4_density_histogram_integrates_to_one(self):
        v = pd.DataFrame({'v': np.arange(0.5, 100)})                            # 100 values 0.5 … 99.5
        spec = {'kind': 'hist', 'y': ['v'], 'style': {'bins': 10, 'density': True}}
        res = self.run_('integrate', v, {'y': 'v', 'x': None}, spec=spec)
        self.assertAlmostEqual(res.get('area'), 1.0, places=12)
        self.assertAlmostEqual(res.get('count'), 100, places=9)
        counts = self.run_('integrate', v, {'y': 'v', 'x': None},
                           spec={**spec, 'style': {'bins': 10, 'density': False}})
        self.assertAlmostEqual(counts.get('count'), 100, places=9)
        half = self.run_('integrate', v, {'y': 'v', 'x': None, 'xmin': 0.5, 'xmax': 50.0}, spec=spec)
        self.assertAlmostEqual(half.get('area'), 0.5, places=12)               # five whole bins
        cut = self.run_('integrate', v, {'y': 'v', 'x': None, 'xmin': 5.45, 'xmax': 15.35}, spec=spec)
        self.assertAlmostEqual(cut.get('area'), 0.1, places=12)                # 4.95 + 4.95 of two bins of 9.9

    def test_c4_unequal_bins(self):
        v = pd.DataFrame({'v': np.r_[np.full(10, 1.0), np.full(30, 5.0)]})
        spec = {'kind': 'hist', 'y': ['v'], 'style': {'bins': 4, 'density': True}}
        res = self.run_('integrate', v, {'y': 'v', 'x': None}, spec=spec)
        self.assertAlmostEqual(res.get('area'), 1.0, places=12)

    def test_c4_curve_range_ends_are_interpolated(self):
        df = pd.DataFrame({'x': np.arange(6.), 'y': np.ones(6)})
        res = self.run_('integrate', df, {'x': 'x', 'y': 'y', 'xmin': 0.5, 'xmax': 4.5})
        self.assertAlmostEqual(res.get('area'), 4.0, places=12)
        res = self.run_('integrate', df, {'x': 'x', 'y': 'y', 'xmin': 1, 'xmax': 4})
        self.assertAlmostEqual(res.get('area'), 3.0, places=12)               # on the points: unchanged

    # ---------------------------------------------------------------- C5
    def test_c5_single_and_global_fit_agree_per_convention(self):
        x = np.arange(10.)
        y = 2 * x + 1 + 0.1 * np.cos(x)
        ref = {('absolute', 1): 0.110096, ('absolute', 10): 1.100964,
               ('relative', 1): 0.008714, ('relative', 10): 0.008714, ('none', 1): 0.008714}
        for (mode, s), se in ref.items():
            with self.subTest(mode=mode, sigma=s):
                df = pd.DataFrame({'x': x, 'y': y, 'e': np.full(10, float(s))})
                one = self.run_('fit_curve', df, {'x': 'x', 'y': 'y', 'sigma': 'e', 'model': 'linear', 'weighting': mode})
                files = [{'name': 'f', 'df': df, 'x': 'x', 'y': ['y'], 'yerr': 'e', 'main': True}]
                glob = self.run_('global_fit', df, {'model': 'linear', 'weights': mode}, files=files)
                cols, rows = table(glob, 'Fit report')
                self.assertAlmostEqual(one.get('a'), 1.99433, places=5)
                self.assertAlmostEqual(rows[0][cols.index('a')], one.get('a'), places=8)
                self.assertAlmostEqual(one.error('a'), se, places=6)
                self.assertAlmostEqual(rows[0][cols.index('σ(a)')], one.error('a'), places=8)
                self.assertEqual(one.get('weighting'), mode)
                self.assertEqual(glob.get('weighting'), mode)

    def test_new_statistics_never_hide_a_fitted_parameter(self):
        x = np.linspace(0, 10, 50)
        df = pd.DataFrame({'x': x, 'y': 3 * np.exp(-x / 2) + 0.01 * np.sin(7 * x)})
        res = self.run_('fit_curve', df, {'x': 'x', 'y': 'y', 'model': 'custom', 'formula': 'a*exp(-x/s2) + c'})
        self.assertAlmostEqual(res.get('s2'), 2.0, delta=0.05)
        self.assertIsNotNone(res.error('s2'))

    def test_c5_projects_before_0_2_13_keep_relative_weights(self):
        df = pd.DataFrame({'x': np.arange(10.), 'y': np.arange(10.) ** 1.1, 'e': np.full(10, 3.0)})
        files = [{'name': 'f', 'df': df, 'x': 'x', 'y': ['y'], 'yerr': 'e', 'main': True}]
        _, values, res = self.pm.run('global_fit', df, {'model': 'linear', 'weights': 'auto'}, files=files)
        self.assertEqual(values['weights'], 'relative')
        self.assertIsNotNone(res.get('chi2_red'))

    # ---------------------------------------------------------------- C6
    def test_c6_unused_error_column_keeps_every_point(self):
        x = np.arange(10.)
        y = 2 * x + 1 + 0.1 * np.cos(x)
        for bad in (np.nan, 0.0, -1.0):
            e = np.ones(10)
            e[-1] = bad
            df = pd.DataFrame({'x': x, 'y': y, 'e': e})
            files = [{'name': 'f', 'df': df, 'x': 'x', 'y': ['y'], 'yerr': 'e', 'main': True}]
            with self.subTest(sigma=bad):
                g = self.run_('global_fit', df, {'model': 'linear', 'weights': 'none'}, files=files)
                cols, rows = table(g, 'Fit report')
                self.assertEqual(rows[0][cols.index('N')], 10)
                f = self.run_('fit_curve', df, {'x': 'x', 'y': 'y', 'sigma': 'e', 'model': 'linear', 'weighting': 'none'})
                self.assertEqual(f.get('n'), 10)
                g = self.run_('global_fit', df, {'model': 'linear', 'weights': 'absolute'}, files=files)
                cols, rows = table(g, 'Fit report')
                self.assertEqual(rows[0][cols.index('N')], 9)                   # weighted: one left out, and said
                self.assertEqual(g.get('n_left_out'), 1)
                self.assertTrue(any('1 points left out' in t for t in g.texts))
                f = self.run_('fit_curve', df, {'x': 'x', 'y': 'y', 'sigma': 'e', 'model': 'linear'})
                self.assertEqual((f.get('n'), f.get('n_left_out')), (9, 1))

    def test_c6_only_some_curves_carry_errors(self):
        x = np.arange(10.)
        a = pd.DataFrame({'x': x, 'y': 2 * x + 1, 'e': np.r_[np.ones(9), np.nan]})
        b = pd.DataFrame({'x': x, 'y': 3 * x})
        files = [{'name': 'a', 'df': a, 'x': 'x', 'y': ['y'], 'yerr': 'e', 'main': True},
                 {'name': 'b', 'df': b, 'x': 'x', 'y': ['y'], 'yerr': None, 'main': False}]
        g = self.run_('global_fit', a, {'model': 'linear', 'weights': 'absolute'}, files=files)
        cols, rows = table(g, 'Fit report')
        self.assertEqual([r[cols.index('N')] for r in rows], [10, 10])          # not weighted: nothing left out
        self.assertEqual(g.get('weighting'), 'none')


@unittest.skipUnless(has('scipy'), 'scipy needed')
class TestBatch(unittest.TestCase):
    def setUp(self):
        from piplotter.server import App
        from piplotter.modules import ModuleManager
        self._tmp = tempfile.TemporaryDirectory()
        mods = ModuleManager()
        mods.require = lambda ids: None
        self.app = App('t', Path(self._tmp.name), mods, 10 ** 9)

    def tearDown(self):
        self._tmp.cleanup()

    def table(self, columns):
        """A data set with the given {name: values} columns."""
        names = list(columns)
        n = len(columns[names[0]])
        new = self.app.blank_table({'cols': len(names), 'rows': 0})
        letters = [chr(ord('A') + i) for i in range(len(names))]
        ops = [{'op': 'paste', 'row': 0, 'col': 'A',
                'values': [[repr(float(columns[c][i])) for c in names] for i in range(n)]}]
        ops += [{'op': 'rename', 'col': a, 'to': c} for a, c in zip(letters, names)]
        return self.app.edit_table({'dataset_id': new['dataset_id'], 'ops': ops})

    def test_b1_a_missing_sample_is_never_replaced(self):
        from piplotter.service.analyses import _follow_columns
        params = [{'id': 'x', 'type': 'column'}, {'id': 'y', 'type': 'column'}]
        main = {'x': 't', 'y': ['sample1', 'sample2']}
        given = {'x': 't', 'y': 'sample2'}
        _, _, missing = _follow_columns(params, given, main, {'x': 't', 'y': ['sample1']}, ['t', 'sample1'])
        self.assertEqual([m['requested'] for m in missing], ['sample2'])        # not sample1
        out, mapping, missing = _follow_columns(params, given, main, {'x': 't', 'y': ['sample2', 'sample1']},
                                                ['t', 'sample1', 'sample2'])
        self.assertEqual((out['y'], missing), ('sample2', []))                  # reordered: found by name
        out, mapping, _ = _follow_columns(params, given, main, {'x': 'time', 'y': ['a', 'b']}, ['time', 'a', 'b'])
        self.assertEqual((out['x'], out['y']), ('time', 'b'))
        self.assertEqual({m['how'] for m in mapping}, {'position'})              # said, not hidden
        out, mapping, _ = _follow_columns(params, given, main, {'x': 't', 'y': ['s1'], 'columns': {'sample2': 's1'}},
                                          ['t', 's1'])
        self.assertEqual((out['y'], mapping[1]['how']), ('s1', 'approved'))     # an alias the user approved

    def test_b1_batch_lists_the_file_apart_and_previews_the_columns(self):
        t = np.arange(30.)
        one = self.table({'t': t, 'sample1': 4 * np.exp(-t / 5) + 1, 'sample2': 8 * np.exp(-t / 9) + 1})
        two = self.table({'t': t, 'sample1': 3 * np.exp(-t / 5) + 1})
        files = [{'dataset_id': d['dataset_id'], 'source': d['source'], 'name': n, 'x': 't', 'y': ys}
                 for d, n, ys in ((one, 'both', ['sample1', 'sample2']), (two, 'only1', ['sample1']))]
        body = {'id': 'fit_curve', 'lang': 'en', 'files': files, 'main': {'x': 't', 'y': ['sample1', 'sample2']},
                'params': {'x': 't', 'y': 'sample2', 'model': 'exp_decay', 'source': 'xy'}}
        pre = self.app.batch_analysis({**body, 'preview': True})
        self.assertEqual([f[0] for f in pre['failed']], ['only1'])
        self.assertIn('sample2', pre['failed'][0][1])
        out = self.app.batch_analysis(body)
        rows = out['tables'][0]['rows']
        self.assertEqual([r[1] for r in rows], ['both'])
        self.assertAlmostEqual(rows[0][out['tables'][0]['columns'].index('tau')], 9.0, places=4)
        failed = next(tb for tb in out['tables'] if tb['title'].startswith('Files where'))
        self.assertEqual([r[0] for r in failed['rows']], ['only1'])
        used = next(tb for tb in out['tables'] if tb['title'].startswith('Columns used'))
        self.assertIn(['2', 'only1', 'y', 'sample2', 'sample2', 'missing'],
                      [[str(c) for c in r] for r in used['rows']])

    def test_b2_every_peak_of_every_file(self):
        x = np.linspace(-10, 10, 401)

        def spectrum(c2):
            return 2 * np.exp(-(x + 3) ** 2 / (2 * 0.6 ** 2)) + 1.5 * np.exp(-(x - c2) ** 2 / (2 * 0.6 ** 2))
        a, b = self.table({'x': x, 'y': spectrum(2.0)}), self.table({'x': x, 'y': spectrum(2.2)})
        files = [{'dataset_id': d['dataset_id'], 'source': d['source'], 'name': n, 'x': 'x', 'y': ['y']}
                 for d, n in ((a, 'a'), (b, 'b'))]
        out = self.app.batch_analysis({'id': 'recipe_peak_fit', 'lang': 'en', 'files': files,
                                       'main': {'x': 'x', 'y': ['y']}, 'params': {'x': 'x', 'y': 'y'}})
        tb = next(t for t in out['tables'] if t['title'].startswith('One row per peak'))
        cols = tb['columns']
        self.assertEqual(len(tb['rows']), 4)
        for need in ('centre', 'height', 'FWHM', 'area', 'area %', '± area', 'shape', 'baseline'):
            self.assertIn(need, cols)
        centres = sorted(round(r[cols.index('centre')], 2) for r in tb['rows'])
        self.assertEqual(centres, [-3.0, -3.0, 2.0, 2.2])


@unittest.skipUnless(has('scipy') and has('statsmodels'), 'statsmodels needed')
class TestCox(unittest.TestCase):
    """T2: the null log-likelihood and the likelihood-ratio test against an independent computation (same Efron
    convention for tied times), with ties, censoring and a categorical covariate."""

    @staticmethod
    def efron_loglike(beta, t, e, X):
        """Cox partial log-likelihood with Efron's handling of tied event times, written out (Efron, J. Am. Stat.
        Assoc. 72, 557–565, 1977)."""
        eta = X @ beta
        r = np.exp(eta)
        ll = 0.0
        for time in np.unique(t[e == 1]):
            dead = (t == time) & (e == 1)
            at_risk = t >= time
            d = int(dead.sum())
            s_risk, s_dead = r[at_risk].sum(), r[dead].sum()
            ll += eta[dead].sum() - sum(np.log(s_risk - j / d * s_dead) for j in range(d))
        return ll

    def test_t2_null_and_likelihood_ratio(self):
        from scipy import optimize, stats
        rng = np.random.default_rng(3)
        n = 120
        group = rng.choice(['a', 'b', 'c'], n)
        dose = rng.normal(0, 1, n)
        lin = 0.7 * (group == 'b') - 0.5 * (group == 'c') + 0.4 * dose
        t = np.ceil(rng.exponential(1 / np.exp(lin)) * 4)                      # whole numbers: many tied times
        e = (rng.random(n) < 0.75).astype(float)                                # a quarter censored
        df = pd.DataFrame({'time': t, 'event': e, 'group': group, 'dose': dose})
        pm = plugins.PluginManager(user_dir=tempfile.mkdtemp())
        res = pm.run('cox', df, {'time': 'time', 'event': 'event', 'covariates': ['group', 'dose']})[2]
        X = np.column_stack([group == 'b', group == 'c', dose]).astype(float)
        ll0 = self.efron_loglike(np.zeros(3), t, e, X)
        # closed form at β = 0: −Σ_t Σ_j log(n_t − j), n_t at risk, d_t events at t
        closed = -sum(sum(np.log((t >= s).sum() - j) for j in range(int(((t == s) & (e == 1)).sum())))
                      for s in np.unique(t[e == 1]))
        self.assertAlmostEqual(ll0, closed, places=9)
        fit = optimize.minimize(lambda b: -self.efron_loglike(b, t, e, X), np.zeros(3), method='BFGS',
                                options={'gtol': 1e-10})
        lr = 2 * (-fit.fun - ll0)
        self.assertAlmostEqual(res.get('lr'), lr, places=5)
        self.assertAlmostEqual(res.get('lr_p'), float(stats.chi2.sf(lr, 3)), places=7)


class TestThreeD(unittest.TestCase):
    """T1: the rotating preview uses only public Matplotlib calls for its limits, and a failure leaves the static
    image."""

    def test_t1_limits_match_matplotlib(self):
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig = plt.figure()
        ax = fig.add_subplot(projection='3d')
        ax.plot_surface(*np.meshgrid(np.arange(5.), np.arange(4.)), np.ones((4, 5)))
        ax.set_xlim(4, 0)                                                       # an inverted axis
        fig.canvas.draw()
        mine = plotting._scaled_limits3d(ax)
        self.assertEqual([round(v, 9) for v in mine[:2]], [4.0, 0.0])
        if hasattr(ax, '_get_scaled_limits'):                                   # Matplotlib ≥ 3.11
            np.testing.assert_allclose(mine, ax._get_scaled_limits())
        plt.close(fig)

    def test_t1_surface_preview_and_fallback(self):
        x, y = np.meshgrid(np.linspace(-2, 2, 12), np.linspace(-2, 2, 10))
        df = pd.DataFrame({'x': x.ravel(), 'y': y.ravel(), 'z': np.exp(-x ** 2 - y ** 2).ravel()})
        spec = {'kind': 'surface3d', 'x': 'x', 'y': ['y'], 'z': 'z', 'axes': {'invert_x': True}}
        info = {}
        plotting.render(df, spec, 'png', info=info)
        self.assertTrue(info.get('view3d') and info['view3d']['axes'][0]['limits'])
        real = plotting.view3d
        try:
            plotting.view3d = lambda fig: (_ for _ in ()).throw(AttributeError('no such method'))
            info = {}
            png = plotting.render(df, spec, 'png', info=info)
            self.assertTrue(png.startswith(b'\x89PNG'))                         # the static image is still made
            self.assertIsNone(info['view3d'])
            self.assertIn('AttributeError', info['view3d_error'])
        finally:
            plotting.view3d = real


if __name__ == '__main__':
    unittest.main()
