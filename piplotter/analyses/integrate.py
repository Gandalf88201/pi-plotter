"""Numerical integration: total area and cumulative integral (scipy.integrate, trapezoid/Simpson)."""
import numpy as np
import pandas as pd

from piplotter import baselines

PLUGIN = {
    'id': 'integrate',
    'order': 40,
    'name': {'en': 'Integral & area', 'it': 'Integrale e area'},
    'category': 'signal',
    'description': {'en': 'Area under the curve between two x values and the cumulative integral.',
                    'it': 'Area sotto la curva tra due valori di x e integrale cumulativo.'},
    'suits': [                                          # figures it suits (piplotter/advisor.py)
        {'signal': 'spectrum', 'score': 68,
         'reason': {'en': 'Area under the signal (or of a band).', 'it': 'Area sotto il segnale (o di una banda).'}},
        {'signal': 'decay', 'score': 55,
         'reason': {'en': 'Area under the curve.', 'it': 'Area sotto la curva.'}},
        {'signal': 'ordered', 'score': 64,
         'reason': {'en': 'Area under the curve.', 'it': 'Area sotto la curva.'}},
    ],
    'requires': ['scipy'],
    'params': [
        {'id': 'x', 'type': 'column', 'optional': True, 'default': 'x', 'label': {'en': 'X (optional)', 'it': 'X (facoltativa)'}},
        {'id': 'y', 'type': 'column', 'default': 'y', 'label': {'en': 'Y', 'it': 'Y'}},
        {'id': 'xmin', 'type': 'float', 'optional': True, 'label': {'en': 'From x =', 'it': 'Da x ='}},
        {'id': 'xmax', 'type': 'float', 'optional': True, 'label': {'en': 'To x =', 'it': 'A x ='}},
        *baselines.params(extra=[('none', {'en': 'none (area down to y = 0)', 'it': 'nessuna (area fino a y = 0)'}),
                                 ('ends', {'en': 'straight line between the ends of the range', 'it': 'retta tra gli estremi dell’intervallo'})],
                          default='none'),
    ],
    'references': ['Virtanen, P. et al. SciPy 1.0. Nature Methods 17, 261–272 (2020). doi:10.1038/s41592-019-0686-2'],
}


def _with_ends(x, y, lo, hi):
    """x and y cut to lo…hi, with the curve interpolated at lo and hi when they fall between two points, so the area
    covers the whole range asked for (y = 1 from 0.5 to 4.5 gives 4, not the 3 between the points inside)."""
    added = []
    for bound in (lo, hi):
        if bound is not None and x[0] < bound < x[-1] and not np.any(x == bound):
            i = int(np.searchsorted(x, bound))
            x, y = np.insert(x, i, bound), np.insert(y, i, np.interp(bound, x, y))
            added.append(bound)
    keep = np.ones(x.size, bool)
    if lo is not None:
        keep &= x >= lo
    if hi is not None:
        keep &= x <= hi
    return x[keep], y[keep], added


def _bins(x, y, p, ctx, b):
    """The area of a histogram as drawn: Σ height × the part of each bin inside the range (a bin cut by the range
    counts for the part inside), and the number of values in it, the same way."""
    edges, counts = ctx.binned['edges'], ctx.binned['counts']
    lo = edges[0] if p['xmin'] is None else max(float(p['xmin']), edges[0])
    hi = edges[-1] if p['xmax'] is None else min(float(p['xmax']), edges[-1])
    if not hi > lo:
        raise ValueError(ctx.tr('The range does not cover any bin of the histogram.',
                                'L’intervallo non copre nessun intervallo dell’istogramma.'))
    width = np.diff(edges)
    inside = np.clip(np.minimum(edges[1:], hi) - np.maximum(edges[:-1], lo), 0, None)
    used = inside > 0
    if p['baseline'] == 'ends':
        c = x[used]
        y = y - np.interp(x, [c[0], c[-1]], [y[used][0], y[used][-1]])
    area_bins = y * inside
    r = ctx.result()
    r.value(ctx.tr('range', 'intervallo'), f'{lo:.6g} … {hi:.6g}')
    if b is not None:
        r.value(ctx.tr('baseline', 'linea di base'), b.label)
        r.cite(*b.refs)
    r.text(ctx.tr(f'Area of the histogram: Σ height × width of its {int(used.sum())} bins in the range (a bin cut by '
                  'the range counts for the part inside).',
                  f'Area dell’istogramma: Σ altezza × larghezza dei suoi {int(used.sum())} intervalli nel range (un '
                  'intervallo tagliato conta per la parte interna).'))
    r.value(ctx.tr('area (bins)', 'area (intervalli)'), float(area_bins.sum()), key='area')
    r.value(ctx.tr('area of |y|', 'area di |y|'), float((np.abs(y) * inside).sum()))
    r.value(ctx.tr('values in the range', 'valori nell’intervallo'), float((counts * inside / width).sum()),
            key='count')
    r.value(ctx.tr('values in the histogram', 'valori nell’istogramma'), float(counts.sum()))
    right = np.minimum(edges[1:], hi)[used]
    label = ctx.tr('cumulative integral', 'integrale cumulativo')
    xname, yname = ctx.signal_names(p['x'], p['y'])
    r.data(pd.DataFrame({xname: right, yname: y[used], label: np.cumsum(area_bins[used])}), name=f'∫ {p["y"]}',
           plot={'kind': 'line', 'x': xname, 'y': [label]})
    return r


def run(df, p, ctx):
    from scipy import integrate
    x, y = ctx.signal(df, p['x'], p['y'])
    order = np.argsort(x, kind='stable')
    x, y = x[order], y[order]
    b = ctx.baseline(x, y, p)                      # on the whole signal, then the range
    if b is not None:
        y = y - b.values
    if ctx.binned:
        return _bins(x, y, p, ctx, b)
    x, y, added = _with_ends(x, y, p['xmin'], p['xmax'])
    if x.size < 2:
        raise ValueError(ctx.tr('Fewer than two points in the range.', 'Meno di due punti nell’intervallo.'))
    if p['baseline'] == 'ends':
        y = y - np.interp(x, [x[0], x[-1]], [y[0], y[-1]])
    r = ctx.result()
    r.value(ctx.tr('range', 'intervallo'), f'{x[0]:.6g} … {x[-1]:.6g}')
    if added:
        r.text(ctx.tr('The curve is interpolated (linearly) at ' + ' and '.join(f'x = {v:.6g}' for v in added)
                      + ', where the range ends between two points.',
                      'La curva è interpolata (linearmente) a ' + ' e '.join(f'x = {v:.6g}' for v in added)
                      + ', dove l’intervallo finisce tra due punti.'))
    if b is not None:
        r.value(ctx.tr('baseline', 'linea di base'), b.label)
        r.cite(*b.refs)
    r.value(ctx.tr('area (trapezoid)', 'area (trapezi)'), integrate.trapezoid(y, x), key='area')
    if x.size >= 3:
        r.value(ctx.tr('area (Simpson)', 'area (Simpson)'), integrate.simpson(y, x=x))
    r.value(ctx.tr('area of |y|', 'area di |y|'), integrate.trapezoid(np.abs(y), x))
    cum = integrate.cumulative_trapezoid(y, x, initial=0)
    label = ctx.tr('cumulative integral', 'integrale cumulativo')
    xname, yname = ctx.signal_names(p['x'], p['y'])
    r.data(pd.DataFrame({xname: x, yname: y, label: cum}), name=f'∫ {p["y"]}',
           plot={'kind': 'line', 'x': xname, 'y': [label]})
    return r
