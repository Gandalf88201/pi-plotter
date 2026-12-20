"""π-plotter figure renderer.

``render(df, spec, fmt)`` turns a DataFrame and a JSON figure specification into PNG, TIFF,
JPEG, PDF, SVG or EPS bytes. It depends only on NumPy, pandas and Matplotlib (seaborn for
strip/swarm plots), so the file can be shipped next to an exported figure and re-run
without π-plotter: ``python make_figure.py``.
"""
import copy
import io
import math
import logging
import re
import warnings

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
from matplotlib import colors as mcolors, dates as mdates, rc_context, style as mstyle, ticker  # noqa: E402
from matplotlib.figure import Figure, SubFigure  # noqa: E402

try:
    from . import catalog, matrices, signals
except ImportError:          # standalone copy next to an exported figure (exporters.script_bundle ships all three)
    import catalog
    import matrices
    import signals

logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)

UNITS = {'in': 1.0, 'cm': 1 / 2.54, 'mm': 1 / 25.4, 'pt': 1 / 72}
MAX_PIXELS = 400e6
MAX_CORR_COLUMNS = 2000      # a larger matrix has more cells than a figure has pixels
SMOOTH_MATRIX = 512          # larger matrices are drawn anti-aliased: nearest-neighbour would drop rows
MAX_DRAWN_SERIES = 2000      # one line, box… per column: beyond this a figure takes minutes (a heat map, not)
WHOLE_TABLE_KINDS = {'heatmap', 'corr', 'contour', 'pairplot', 'pie', 'hexbin', 'hist2d', 'surface3d'}   # not one artist per column

DEFAULT_SPEC = {
    'version': catalog.SPEC_VERSION,  # of the description (schema.py)
    'kind': 'line', 'lang': 'en',
    'x': None, 'y': [], 'y2': [], 'hue': None, 'z': None, 'xerr': None, 'yerr': None,
    'series': {},
    'overlays': [],
    'figure': {'width': 89, 'height': 67, 'units': 'mm', 'dpi': 600, 'transparent': False, 'background': '#ffffff'},
    'text': {'title': '', 'xlabel': '', 'ylabel': '', 'y2label': '', 'zlabel': '', 'font': '', 'size': 8,
             'title_size': 9, 'label_size': 8, 'tick_size': 7, 'legend_size': 7, 'mathtext': 'dejavusans',
             'bold_labels': False},
    'axes': {'xscale': 'linear', 'yscale': 'linear', 'xmin': None, 'xmax': None, 'ymin': None, 'ymax': None,
             'zmin': None, 'zmax': None, 'xbreak': None, 'ybreak': None, 'xbreak_scale': None, 'ybreak_scale': None,
             'y2min': None, 'y2max': None, 'grid': 'auto', 'tick_direction': 'in', 'minor_ticks': True,
             'mirror_ticks': True, 'spines': 'box', 'invert_x': False, 'invert_y': False, 'aspect': 'auto',
             'xrotation': 0, 'sci': False, 'linewidth': 0.8},
    'legend': {'show': 'auto', 'loc': 'best', 'frame': False, 'ncol': 1, 'title': '', 'pos': None},
    'style': {'base': 'publication', 'palette': 'okabe-ito', 'cmap': 'viridis', 'cmap_reverse': False,
              'linewidth': 1.2, 'linestyle': '-', 'marker': '', 'markersize': 4, 'alpha': 1.0,
              'bins': 30, 'density': False, 'stacked': False, 'fill': True, 'levels': 12, 'contour_lines': True,
              'gridsize': 40, 'fit': 'linear', 'fit_degree': 2, 'annotate': False, 'capsize': 2,
              'error_style': 'bars', 'colorbar': True, 'vmin': None, 'vmax': None, 'polar_degrees': True,
              'bar_width': 0.8, 'agg': 'mean', 'show_fliers': True,
              'elev': 25, 'azim': -60, 'wireframe': False, 'connect': False, 'step_where': 'mid',
              'corr_method': 'pearson'},
    # A magnified region of the figure in a small box of its own: the region (xmin…ymax, y empty = the data's),
    # where the box goes ('upper right'…) and its size in % of the axes; lines link it to the region.
    'inset': {'show': False, 'xmin': None, 'xmax': None, 'ymin': None, 'ymax': None, 'where': 'upper right',
              'size': 40, 'lines': True},
    # Texts the user dragged on the figure: {id: [dx, dy]} in points from where they are drawn by default
    # (titles, axis labels) or from the point they label (value labels); see movables().
    'moved': {},
    # Texts the user rewrote on the figure that have no field of their own (value labels, slice labels,
    # panel titles…): {id: text}. Titles and axis labels are written in spec['text'] instead.
    'texts': {},
    # Each curve scaled on its own (spectra of different intensity compared by their shape): mode 'none', 'max'
    # (highest value = 1), 'absmax' (highest |value| = 1), 'minmax' (from 0 to 1), 'area' (area = 1) or 'at'
    # (value at X = at is 1); xmin…xmax: the X range where the highest value, the lowest or the area are taken
    # (empty = the whole curve). See normalize_frame.
    'normalize': {'mode': 'none', 'xmin': None, 'xmax': None, 'at': None},
}

LABELS = {
    'en': {'count': 'Count', 'density': 'Density', 'probability': 'Cumulative probability', 'value': 'Value',
           'index': 'Index', 'fit': 'fit', 'frequency': 'Frequency', 'correlation': 'Correlation',
           'normalised': '{name} (normalised)', 'norm_value': 'Normalised intensity'},
    'it': {'count': 'Conteggio', 'density': 'Densità', 'probability': 'Probabilità cumulativa', 'value': 'Valore',
           'index': 'Indice', 'fit': 'fit', 'frequency': 'Frequenza', 'correlation': 'Correlazione',
           'normalised': '{name} (normalizzata)', 'norm_value': 'Intensità normalizzata'},
}


class SpecError(ValueError):
    """The specification does not fit the data (missing column, wrong type…).

    key and vars, when given, let the interface show the message in its own language."""

    def __init__(self, message, key=None, **values):
        super().__init__(message)
        self.key, self.values = key, values


# ------------------------------------------------------------------ spec helpers
def deep_merge(base, override):
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict) and key != 'series':
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def normalize_spec(spec):
    spec = deep_merge(DEFAULT_SPEC, spec or {})
    if spec['kind'] not in catalog.KINDS:
        raise SpecError(f'Unknown plot type: {spec["kind"]}')
    for key in ('y', 'y2'):
        v = spec.get(key) or []
        spec[key] = [v] if isinstance(v, str) else [c for c in v if c]
    for key in ('x', 'hue', 'z', 'xerr', 'yerr'):
        spec[key] = spec.get(key) or None
    spec['overlays'] = [o for o in (spec.get('overlays') or []) if isinstance(o, dict)]
    moved = spec.get('moved') if isinstance(spec.get('moved'), dict) else {}
    spec['moved'] = {str(k): (float(v[0]), float(v[1])) for k, v in moved.items()
                     if isinstance(v, (list, tuple)) and len(v) == 2 and all(_num(c) is not None for c in v)}
    texts = spec.get('texts') if isinstance(spec.get('texts'), dict) else {}
    spec['texts'] = {str(k): str(v) for k, v in texts.items() if isinstance(v, (str, int, float)) and str(v) != ''}
    pos = spec['legend'].get('pos')
    spec['legend']['pos'] = (tuple(float(c) for c in pos) if isinstance(pos, (list, tuple)) and len(pos) == 2
                             and all(_num(c) is not None for c in pos) else None)
    spec['extra'] = [e for e in (spec.get('extra') or []) if isinstance(e, dict)]
    # Boxes of values the user put in the figure from any analysis (not tied to a curve): {id, text, hidden, color}.
    spec['notes'] = [n for n in (spec.get('notes') or []) if isinstance(n, dict) and str(n.get('text') or '').strip()]
    # Reference lines and bands: {id, axis 'x' (vertical) | 'y' (horizontal), value, to (a band up to there),
    # label, color, linestyle, hidden}.
    spec['refs'] = [r for r in (spec.get('refs') or []) if isinstance(r, dict) and r.get('axis') in ('x', 'y')
                    and _ref_value(r.get('value')) is not None]
    spec['main_pos'] = int(_num(spec.get('main_pos')) or 0)
    return spec


def _num(v):
    if v is None or v == '':
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def figure_size(spec):
    f = spec['figure']
    k = UNITS.get(f.get('units', 'mm'), UNITS['mm'])
    w = max(0.5, float(f['width']) * k)
    h = max(0.5, float(f['height']) * k)
    return w, h


def palette_colors(name, n):
    n = max(1, n)
    if str(name).startswith('cmap:'):
        cmap = matplotlib.colormaps[name[5:]]
        return [mcolors.to_hex(cmap(v)) for v in (np.linspace(0.05, 0.9, n) if n > 1 else [0.3])]
    if name == 'style':
        cyc = matplotlib.rcParams['axes.prop_cycle'].by_key().get('color', ['#000000'])
        return [cyc[i % len(cyc)] for i in range(n)]
    base = catalog.PALETTES.get(name) or catalog.PALETTES['okabe-ito']
    return [base[i % len(base)] for i in range(n)]


def palette_previews(n=8):
    """Colours of the palettes that are not a fixed list, for the page's preview: each colour-map
    palette, and the 'style' palette for every style sheet that can be loaded."""
    out = {name: palette_colors(name, n) for name in catalog.PALETTES if name.startswith('cmap:')}
    styles = {}
    for key in catalog.STYLES:
        try:
            with warnings.catch_warnings():          # third-party style packages may warn on import
                warnings.simplefilter('ignore')
                with style_context({'style': {'base': key}}):
                    styles[key] = [mcolors.to_hex(c) for c in palette_colors('style', n)]
        except Exception:            # style sheet of a module that is not installed
            continue
    out['style'] = styles
    return out


def get_cmap(spec):
    name = spec['style'].get('cmap') or 'viridis'
    if name.startswith('cmc.'):
        import cmcrameri  # noqa: F401  (registers the cmc.* colormaps)
    cmap = matplotlib.colormaps[name]
    return cmap.reversed() if spec['style'].get('cmap_reverse') else cmap


# ------------------------------------------------------------------ normalisation
# Each curve (a Y column, in each group of the colour column, of each file) is scaled on its own, as spectra
# measured with different intensities are compared by their shape: y' = (y − offset) · scale. The data are not
# changed; the figure, its exports and the analyses run on it see the curves so scaled.
NORMALIZE_MODES = ('none', 'max', 'absmax', 'minmax', 'area', 'at')
NORMALIZE_KINDS = {'line', 'scatter', 'step', 'area', 'stem', 'errorbar', 'regression', 'polar', 'waterfall'}


def normalizing(spec):
    """The figure's normalisation ({'mode', 'xmin', 'xmax', 'at'}) when it has one that its kind can draw, else None.
    spec may be the page's (not completed with the defaults)."""
    norm = spec.get('normalize') if isinstance(spec.get('normalize'), dict) else {}
    return norm if norm.get('mode') in NORMALIZE_MODES[1:] and spec.get('kind', 'line') in NORMALIZE_KINDS else None


def _trapezoid(y, x):
    f = getattr(np, 'trapezoid', None) or np.trapz            # NumPy < 2 (a figure re-run without π-plotter)
    return float(f(y, x))


def curve_factor(x, y, norm, name=''):
    """(offset, scale) such that (y − offset) · scale is the curve normalised as norm says; x, y: numbers."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    mode = norm.get('mode')
    if mode == 'at':
        x0 = _num(norm.get('at'))
        if x0 is None:
            raise SpecError('Type the X at which the curves are made 1.', 'norm_at_missing')
        if not x.size or not x.min() <= x0 <= x.max():
            raise SpecError(f'X = {x0:g} is outside the curve “{name}”.', 'norm_at_outside', x=x0, name=name)
        order = np.argsort(x, kind='stable')
        v = float(np.interp(x0, x[order], y[order]))
        if not v > 0:
            raise SpecError(f'The value of “{name}” at X = {x0:g} is {v:.3g}: only a positive value can be made 1.',
                            'norm_at_value', name=name, x=x0, value=f'{v:.3g}')
        return 0.0, 1.0 / v
    lo, hi = _num(norm.get('xmin')), _num(norm.get('xmax'))
    if lo is not None and hi is not None and lo > hi:
        lo, hi = hi, lo
    inside = np.ones(x.size, bool)
    if lo is not None:
        inside &= x >= lo
    if hi is not None:
        inside &= x <= hi
    x, y = x[inside], y[inside]
    if not y.size:
        raise SpecError(f'The curve “{name}” has no point in the X range chosen for the normalisation.',
                        'norm_empty', name=name)
    if mode == 'max':
        top = float(y.max())
        if not top > 0:
            raise SpecError(f'The highest value of “{name}” is {top:.3g}: it cannot be made 1 '
                            '(choose “highest |value| = 1” or “from 0 to 1”).', 'norm_max', name=name, value=f'{top:.3g}')
        return 0.0, 1.0 / top
    if mode == 'absmax':
        top = float(np.abs(y).max())
        if not top > 0:
            raise SpecError(f'The curve “{name}” is zero: it cannot be normalised.', 'norm_zero', name=name)
        return 0.0, 1.0 / top
    if mode == 'minmax':
        low, top = float(y.min()), float(y.max())
        if not top > low:
            raise SpecError(f'The curve “{name}” is flat: it cannot be normalised.', 'norm_flat', name=name)
        return low, 1.0 / (top - low)
    if mode == 'area':
        order = np.argsort(x, kind='stable')
        area = _trapezoid(y[order], x[order]) if x.size > 1 else 0.0
        if not area > 0:
            raise SpecError(f'The area under “{name}” is {area:.3g}: only a positive area can be made 1.',
                            'norm_area', name=name, value=f'{area:.3g}')
        return 0.0, 1.0 / area
    return 0.0, 1.0


def normalize_frame(df, spec, x=None, ys=(), yerr=None, hue=None, also=None):
    """df with each curve of the Y columns ys normalised (spec['normalize']): every column in every group of hue
    on its own, its error column yerr scaled with the first of them. x None: the row number (in its group), as
    the figure draws it. also: another table with the same columns (the excluded rows), scaled with the factors
    of the curves of df. Returns (df, also), unchanged when the figure is not normalised."""
    norm = normalizing(spec)
    ys = [c for c in dict.fromkeys(ys or []) if c in df.columns]
    if norm is None or not ys or (x and x not in df.columns):
        return df, also
    hue = hue if hue and hue in df.columns else None
    dates = bool(x) and pd.api.types.is_datetime64_any_dtype(df[x])
    if dates and (norm['mode'] in ('area', 'at') or _num(norm.get('xmin')) is not None
                  or _num(norm.get('xmax')) is not None):
        raise SpecError('With dates on X the curves can only be normalised on their whole length, by their highest '
                        'value or from 0 to 1.', 'norm_dates')

    def numeric(frame, col):
        v = frame[col]
        if pd.api.types.is_datetime64_any_dtype(v) or pd.api.types.is_bool_dtype(v):
            return None
        v = pd.to_numeric(v, errors='coerce')
        return v.astype(float) if v.notna().any() else None    # text: left as it is (the figure says so)

    def groups(frame):
        if hue is None:
            return {None: np.arange(len(frame))}
        return frame.groupby(hue, sort=True, observed=True, dropna=True).indices

    frames = [df.copy()] + ([also.copy()] if also is not None else [])
    for frame in frames:
        for col in [*ys, *([yerr] if yerr and yerr in frame.columns else [])]:
            v = numeric(frame, col) if col in frame.columns else None
            if v is not None:
                frame[col] = v
    places = [groups(frame) for frame in frames]
    for col in ys:
        if numeric(df, col) is None:
            continue
        for g, pos in places[0].items():
            yv = frames[0][col].to_numpy(float)[pos]
            if not np.isfinite(yv).any():
                continue
            xv = (np.arange(len(pos), dtype=float) if not x or dates
                  else pd.to_numeric(df[x].iloc[pos], errors='coerce').to_numpy(float))
            offset, scale = curve_factor(xv, yv, norm, col if g is None else f'{col} · {g}')
            for frame, where in zip(frames, places):
                rows = where.get(g)
                if rows is None or not len(rows) or col not in frame.columns:
                    continue
                k = frame.columns.get_loc(col)
                frame.iloc[rows, k] = (frame.iloc[rows, k].to_numpy(float) - offset) * scale
                if yerr and col == ys[0] and yerr in frame.columns and frame[yerr].dtype.kind == 'f':
                    e = frame.columns.get_loc(yerr)
                    frame.iloc[rows, e] = frame.iloc[rows, e].to_numpy(float) * scale
    return frames[0], (frames[1] if also is not None else None)


def _as_list(v):
    return [v] if isinstance(v, str) else [c for c in (v or []) if c]


def figure_data(df, spec, extra_data=None, masked=None):
    """The data of the figure as drawn: the curves of the main file (and its excluded rows, masked) and of each other
    file (extra_data: {extra id: DataFrame}) normalised when the figure says so. spec may be the page's.
    Returns (df, extra_data, masked)."""
    if normalizing(spec) is None:
        return df, extra_data, masked
    df, masked = normalize_frame(df, spec, spec.get('x') or None, [*_as_list(spec.get('y')), *_as_list(spec.get('y2'))],
                                 spec.get('yerr') or None, spec.get('hue') or None, also=masked)
    if extra_data:
        extra_data = dict(extra_data)
        for e in spec.get('extra') or []:
            if isinstance(e, dict) and e.get('id') in extra_data:
                extra_data[e['id']] = normalize_frame(extra_data[e['id']], spec, e.get('x') or None,
                                                      _as_list(e.get('y')), e.get('yerr') or None)[0]
    return df, extra_data, masked


# ------------------------------------------------------------------ data helpers
class Data:
    def __init__(self, df, spec):
        self.df, self.spec = df, spec
        for col in [spec['x'], spec['hue'], spec['z'], spec['xerr'], spec['yerr'], *spec['y'], *spec['y2']]:
            if col is not None and col not in df.columns:
                raise SpecError(f'Column not found: {col}')
        self.lang = LABELS.get(spec.get('lang'), LABELS['en'])
        self.label_prefix = ''      # file name, when several files share a figure
        self.key_prefix = ''        # series-style key prefix of that file

    def col(self, name, frame=None):
        frame = self.df if frame is None else frame
        if name is None:
            return pd.Series(np.arange(len(frame)), index=frame.index, name=self.lang['index'])
        return frame[name]

    def numeric(self, name, frame=None):
        s = self.col(name, frame)
        if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
            return s
        conv = pd.to_numeric(s, errors='coerce')
        if conv.notna().sum() == 0 and s.notna().sum():
            raise SpecError(f'Column "{name}" is not numeric.')
        return conv

    def groups(self, frame=None):
        frame = self.df if frame is None else frame
        hue = self.spec['hue']
        if not hue:
            return [(None, frame)]
        return [(g, sub) for g, sub in frame.groupby(hue, sort=True, observed=True, dropna=True)]

    def xy(self, ycol, frame=None):
        frame = self.df if frame is None else frame
        x = self.numeric(self.spec['x'], frame) if self.spec['x'] else self.col(None, frame)
        y = self.numeric(ycol, frame)
        ok = x.notna() & y.notna()
        return x[ok].to_numpy(), y[ok].to_numpy(), ok

    def values(self, ycol, frame=None):
        v = self.numeric(ycol, frame)
        v = v.to_numpy(dtype=float) if not pd.api.types.is_datetime64_any_dtype(v) else v.dropna().to_numpy()
        return v[np.isfinite(v)] if v.dtype.kind == 'f' else v


class ColorLog:
    """The colour each series and each analysis layer really got, in drawing order, so the page can
    show them in its Series and Overlays panels (panel = figure, whatever the palette).

    Series beyond MAX_SERIES are not logged: the list travels in an HTTP header, and a panel with
    thousands of rows (e.g. colour by a numeric column) would be useless anyway.
    """

    MAX_SERIES = 200

    def __init__(self):
        self.series, self.overlays, self._keys = [], [], set()

    def add_series(self, key, label, color):
        key = str(key)
        if key not in self._keys and len(self.series) < self.MAX_SERIES:
            self._keys.add(key)
            self.series.append({'key': key, 'label': str(label), 'color': mcolors.to_hex(color)})

    def add_overlay(self, oid, label, color):
        key = f'overlay:{oid}'
        if key not in self._keys:
            self._keys.add(key)
            self.overlays.append({'key': key, 'overlay': str(oid), 'label': str(label),
                                  'color': mcolors.to_hex(color)})

    def entries(self):
        return self.series + self.overlays


class Series:
    """Style of one plotted series: palette colour + per-column overrides.

    log: a ColorLog that records the colour each series really got.
    """

    def __init__(self, spec, log=None, n=12):
        self.spec = spec
        self.count = 0
        # A colour-map palette is sampled once per series, end to end; the others keep their full cycle.
        palette = str(spec['style']['palette'])
        self.colors = palette_colors(palette, n if palette.startswith('cmap:') else 12)
        self.log = log
        self.used = {}                       # label → colour, so a layer can follow the colour of its series

    def next(self, key, label):
        st = self.spec['style']
        over = self.spec['series'].get(str(key), {}) if key is not None else {}
        color = over.get('color') or self.colors[self.count % len(self.colors)]
        self.count += 1
        self.used.setdefault(str(label), color)
        if self.log is not None and key is not None and not str(key).startswith('overlay:'):
            self.log.add_series(key, label, color)
        return {
            'color': color, 'label': over.get('label') or label,
            'linestyle': over.get('linestyle') or st['linestyle'],
            'marker': over.get('marker', st['marker']) or None,
            'linewidth': float(over.get('linewidth') or st['linewidth']),
            'markersize': float(over.get('markersize') or st['markersize']),
            'alpha': float(over.get('alpha') if over.get('alpha') not in (None, '') else st['alpha']),
        }


def _series_label(ycol, group, n_y):
    if group is None:
        return str(ycol)
    return f'{group}' if n_y == 1 else f'{ycol} · {group}'


# ------------------------------------------------------------------ plot kinds
def _label(d, base, single):
    """Series label; with several files the file name is shown (alone when the file has one series)."""
    if not d.label_prefix:
        return base
    return d.label_prefix if single else f'{d.label_prefix} · {base}'


def _xy_loop(ax, d, ser, ycols, draw):
    for ycol in ycols:
        for g, sub in d.groups():
            x, y, ok = d.xy(ycol, sub)
            if not len(x):
                continue
            key = d.key_prefix + (ycol if g is None else f'{ycol}::{g}')
            st = ser.next(key, _label(d, _series_label(ycol, g, len(ycols)), len(ycols) == 1 and g is None))
            draw(x, y, st, sub[ok])


DRAW_LIMIT = 100_000                # a line with more points (and no markers) is drawn from its M4 points
DRAW_BUCKETS = 6000                 # x slices: more than the pixel columns of a 10-inch-wide figure at 600 dpi


def _drawn_points(x, y, axes):
    """A very long line without markers: only the first, last, lowest and highest point of each of DRAW_BUCKETS
    slices of the x shown (signals.m4_indices; the figure's X limits, as when zoomed) — the same picture up to
    antialiasing, drawn and exported in about half the time. The data, the analyses and the points clicked on the
    figure still use every point. Dates and x not in order are drawn as they are."""
    if len(x) <= DRAW_LIMIT or np.asarray(x).dtype.kind not in 'fiu':
        return x, y
    xf = np.asarray(x, float)
    if not np.all(np.diff(xf) >= 0):
        return x, y
    lims = [v for v in (_ref_value(axes.get('xmin')), _ref_value(axes.get('xmax'))) if v is not None]
    a, b = 0, xf.size
    if len(lims) == 2:
        lo, hi = sorted(lims)
        a = max(0, int(np.searchsorted(xf, lo)) - 1)             # one point past each limit: the line reaches it
        b = min(xf.size, int(np.searchsorted(xf, hi, side='right')) + 1)
    elif len(lims) == 1:
        return x, y
    idx = a + signals.m4_indices(xf[a:b], np.asarray(y)[a:b], DRAW_BUCKETS)
    return x[idx], y[idx]


def plot_line(ax, d, ser, ycols):
    def draw(x, y, st, sub):
        if not st['marker'] or st['marker'] in ('none', 'None'):
            x, y = _drawn_points(x, y, d.spec['axes'])
        ax.plot(x, y, color=st['color'], ls=st['linestyle'], lw=st['linewidth'], marker=st['marker'],
                ms=st['markersize'], alpha=st['alpha'], label=st['label'])
    _xy_loop(ax, d, ser, ycols, draw)


def plot_step(ax, d, ser, ycols):
    _xy_loop(ax, d, ser, ycols, lambda x, y, st, sub: ax.step(
        x, y, where=d.spec['style'].get('step_where') if d.spec['style'].get('step_where') in ('pre', 'post') else 'mid',
        color=st['color'], ls=st['linestyle'], lw=st['linewidth'], alpha=st['alpha'],
        label=st['label']))


def plot_scatter(ax, d, ser, ycols):
    spec, out = d.spec, {}
    z = spec['z']

    def draw(x, y, st, sub):
        size = st['markersize'] ** 2
        if z:
            c = d.numeric(z, sub).to_numpy()
            out['mappable'] = ax.scatter(x, y, c=c, cmap=get_cmap(spec), s=size, marker=st['marker'] or 'o',
                                         alpha=st['alpha'], linewidths=0, label=st['label'],
                                         vmin=_num(spec['style']['vmin']), vmax=_num(spec['style']['vmax']))
        else:
            ax.scatter(x, y, color=st['color'], s=size, marker=st['marker'] or 'o', alpha=st['alpha'],
                       linewidths=0, label=st['label'])
    _xy_loop(ax, d, ser, ycols, draw)
    if out.get('mappable') is not None:
        return out['mappable'], z


def plot_area(ax, d, ser, ycols):
    st_all = d.spec['style']
    if st_all['stacked'] and len(ycols) > 1:
        frame = d.df.dropna(subset=ycols)
        x = d.numeric(d.spec['x'], frame).to_numpy() if d.spec['x'] else np.arange(len(frame))
        styles = [ser.next(y, str(y)) for y in ycols]
        ax.stackplot(x, *[d.numeric(y, frame).to_numpy() for y in ycols], labels=[s['label'] for s in styles],
                     colors=[s['color'] for s in styles], alpha=styles[0]['alpha'] * 0.85)
        return

    def draw(x, y, st, sub):
        ax.fill_between(x, y, alpha=0.3 * st['alpha'], color=st['color'], linewidth=0)
        ax.plot(x, y, color=st['color'], lw=st['linewidth'], alpha=st['alpha'], label=st['label'])
    _xy_loop(ax, d, ser, ycols, draw)


def plot_stem(ax, d, ser, ycols):
    def draw(x, y, st, sub):
        markerline, stemlines, baseline = ax.stem(x, y, label=st['label'])
        markerline.set(color=st['color'], markersize=st['markersize'], marker=st['marker'] or 'o')
        stemlines.set(color=st['color'], linewidth=st['linewidth'])
        baseline.set(color='0.4', linewidth=0.6)
    _xy_loop(ax, d, ser, ycols, draw)


def plot_errorbar(ax, d, ser, ycols):
    spec = d.spec
    band = spec['style']['error_style'] == 'band'

    def draw(x, y, st, sub):
        yerr = d.numeric(spec['yerr'], sub).to_numpy() if spec['yerr'] else None
        xerr = d.numeric(spec['xerr'], sub).to_numpy() if spec['xerr'] else None
        if band and yerr is not None:
            ax.fill_between(x, y - yerr, y + yerr, color=st['color'], alpha=0.25 * st['alpha'], linewidth=0)
            ax.plot(x, y, color=st['color'], lw=st['linewidth'], ls=st['linestyle'], marker=st['marker'],
                    ms=st['markersize'], label=st['label'], alpha=st['alpha'])
        else:
            ax.errorbar(x, y, yerr=yerr, xerr=xerr, color=st['color'], ls=st['linestyle'] if st['marker'] else 'none',
                        lw=st['linewidth'], marker=st['marker'] or 'o', ms=st['markersize'],
                        capsize=float(spec['style']['capsize']), elinewidth=max(0.5, st['linewidth'] * 0.7),
                        alpha=st['alpha'], label=st['label'])
    _xy_loop(ax, d, ser, ycols, draw)


def fit_curve(x, y, model, degree=2):
    """Least-squares fit. Returns (callable, equation text, R²)."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if model == 'poly':
        deg = int(max(1, min(9, degree)))
        coef = np.polyfit(x, y, deg)
        f = np.poly1d(coef)
        terms = []
        for i, c in enumerate(coef):
            p = deg - i
            terms.append(f'{c:.4g}' + ('' if p == 0 else 'x' if p == 1 else f'x^{p}'))
        eq = 'y = ' + ' + '.join(terms).replace('+ -', '− ')
    elif model == 'exp':
        ok = y > 0
        b, a = np.polyfit(x[ok], np.log(y[ok]), 1)
        f = lambda t: np.exp(a) * np.exp(b * t)  # noqa: E731
        eq = f'y = {np.exp(a):.4g}·e^({b:.4g}x)'
        x, y = x[ok], y[ok]
    elif model == 'log':
        ok = x > 0
        a, b = np.polyfit(np.log(x[ok]), y[ok], 1)
        f = lambda t: a * np.log(t) + b  # noqa: E731
        eq = f'y = {a:.4g}·ln x + {b:.4g}'
        x, y = x[ok], y[ok]
    elif model == 'power':
        ok = (x > 0) & (y > 0)
        b, a = np.polyfit(np.log(x[ok]), np.log(y[ok]), 1)
        f = lambda t: np.exp(a) * t ** b  # noqa: E731
        eq = f'y = {np.exp(a):.4g}·x^{b:.4g}'
        x, y = x[ok], y[ok]
    else:
        m, q = np.polyfit(x, y, 1)
        f = lambda t: m * t + q  # noqa: E731
        eq = f'y = {m:.4g}x + {q:.4g}'.replace('+ -', '− ')
    resid = y - f(x)
    ss_tot = np.sum((y - y.mean()) ** 2)
    r2 = 1 - np.sum(resid ** 2) / ss_tot if ss_tot > 0 else float('nan')
    return f, eq, r2


def plot_regression(ax, d, ser, ycols):
    st_all = d.spec['style']

    def draw(x, y, st, sub):
        x = x.astype(float)
        ax.scatter(x, y, color=st['color'], s=st['markersize'] ** 2, marker=st['marker'] or 'o',
                   alpha=0.75 * st['alpha'], linewidths=0, label=st['label'])
        if len(x) < 3:
            return
        f, eq, r2 = fit_curve(x, y, st_all['fit'], st_all['fit_degree'])
        lo, hi = np.nanmin(x), np.nanmax(x)
        if st_all['fit'] in ('log', 'power'):
            lo = max(lo, np.nanmin(x[x > 0]) if np.any(x > 0) else lo)
        t = np.linspace(lo, hi, 300)
        ax.plot(t, f(t), color=st['color'], lw=st['linewidth'], ls='-',
                label=f'{eq}  (R² = {r2:.4f})')
    _xy_loop(ax, d, ser, ycols, draw)


def _aggregate(d, ycols):
    """Bar data: rows = categories of x (aggregated when repeated), columns = series."""
    spec, df = d.spec, d.df
    agg = spec['style']['agg'] or 'mean'
    x = spec['x']
    if not ycols:
        if not x:
            raise SpecError('Choose an X column (categories) or at least one Y column.')
        counts = df[x].value_counts(sort=False)
        try:
            counts = counts.sort_index()
        except TypeError:
            pass
        return counts.to_frame(d.lang['count']), None
    if agg != 'count':                   # a text Y: "not numeric", as for the other kinds, not a pandas error
        df = df.assign(**{c: d.numeric(c) for c in ycols})
    if spec['hue'] and len(ycols) == 1:
        if not x:
            raise SpecError('Grouped bars need an X column.')
        table = df.pivot_table(index=x, columns=spec['hue'], values=ycols[0], aggfunc=agg, observed=True)
        table.columns = [str(c) for c in table.columns]
        return table, None
    if x is None:
        frame = df[ycols].copy()
        frame.index = np.arange(1, len(frame) + 1)
        err = df[[spec['yerr']]].set_index(frame.index) if spec['yerr'] else None
        return frame, err
    if df[x].duplicated().any():
        grouped = df.groupby(x, sort=True, observed=True)[ycols]
        table = grouped.agg(agg)
        err = grouped.std() if agg == 'mean' and not spec['yerr'] else None
        return table, err
    frame = df.set_index(x)[ycols]
    err = df.set_index(x)[[spec['yerr']]] if spec['yerr'] else None
    return frame, err


def plot_bar(ax, d, ser, ycols, horizontal=False):
    table, err = _aggregate(d, ycols)
    cats = [str(c) if not isinstance(c, float) else f'{c:g}' for c in table.index]
    pos = np.arange(len(cats))
    k = table.shape[1]
    stacked = d.spec['style']['stacked'] and k > 1
    width = float(d.spec['style']['bar_width'])
    w = width if stacked else width / k
    base = np.zeros(len(cats))
    for j, col in enumerate(table.columns):
        st = ser.next(col, str(col))
        vals = pd.to_numeric(table[col], errors='coerce').to_numpy(dtype=float)
        offs = pos if stacked else pos - width / 2 + w * (j + 0.5)
        e = None
        if err is not None:
            ecol = col if col in err.columns else err.columns[0]
            e = pd.to_numeric(err[ecol], errors='coerce').to_numpy(dtype=float)
        kw = dict(color=st['color'], alpha=st['alpha'], label=st['label'], edgecolor='black',
                  linewidth=max(0.0, d.spec['axes']['linewidth'] * 0.6),
                  error_kw={'elinewidth': 0.8, 'capsize': float(d.spec['style']['capsize'])})
        if horizontal:
            ax.barh(offs, vals, height=w, left=base if stacked else None, xerr=e, **kw)
        else:
            ax.bar(offs, vals, width=w, bottom=base if stacked else None, yerr=e, **kw)
        if stacked:
            base = base + np.nan_to_num(vals)
    if horizontal:
        ax.set_yticks(pos, cats)
    else:
        ax.set_xticks(pos, cats)
    return None


def _dist_groups(d, ycols):
    """[(label, key, values)] for distribution plots: one per y column, or per hue/x group of one y."""
    out = []
    group_col = d.spec['hue'] or (d.spec['x'] if d.spec['kind'] in ('box', 'violin', 'strip', 'swarm') else None)
    if group_col and len(ycols) == 1:
        for g, sub in d.df.groupby(group_col, sort=True, observed=True):
            out.append((_label(d, str(g), False), d.key_prefix + f'{ycols[0]}::{g}', d.values(ycols[0], sub)))
        return out
    if not ycols and d.spec['x']:
        ycols = [d.spec['x']]
    for y in ycols:
        out.append((_label(d, str(y), len(ycols) == 1), d.key_prefix + y, d.values(y)))
    if not out:
        raise SpecError('Choose at least one Y column.')
    return out


def plot_hist(ax, d, ser, ycols):
    st_all = d.spec['style']
    groups = _dist_groups(d, ycols)
    stacked = st_all['stacked'] and len(groups) > 1
    data = [v for _, _, v in groups]
    styles = [ser.next(k, lab) for lab, k, _ in groups]
    bins = int(st_all['bins']) if str(st_all['bins']).isdigit() else st_all['bins']
    allv = np.concatenate([np.asarray(v, dtype=float) for v in data]) if data else np.array([])
    if allv.size and isinstance(bins, int):
        bins = np.histogram_bin_edges(allv[np.isfinite(allv)], bins=bins)
    if stacked:
        ax.hist(data, bins=bins, density=st_all['density'], stacked=True, histtype='stepfilled',
                color=[s['color'] for s in styles], label=[s['label'] for s in styles], alpha=styles[0]['alpha'],
                edgecolor='black', linewidth=0.4)
    else:
        many = len(groups) > 1
        for v, st in zip(data, styles):
            ax.hist(v, bins=bins, density=st_all['density'], histtype='stepfilled', color=st['color'],
                    alpha=min(st['alpha'], 0.55) if many else st['alpha'], label=st['label'],
                    edgecolor=st['color'] if many else 'black', linewidth=0.6 if many else 0.4)
    return d.lang['density'] if st_all['density'] else d.lang['count']


def kde_curve(v, n=1024):
    """Gaussian KDE on a grid (Silverman bandwidth, binned for speed)."""
    v = np.asarray(v, dtype=float)
    v = v[np.isfinite(v)]
    if v.size < 2:
        raise SpecError('A density curve needs at least two values.')
    sd = v.std(ddof=1)
    iqr = np.subtract(*np.percentile(v, [75, 25]))
    s = min(sd, iqr / 1.34) if iqr > 0 else sd
    bw = 0.9 * s * v.size ** -0.2 if s > 0 else max(abs(v.mean()) * 1e-3, 1e-9)
    lo, hi = v.min() - 3 * bw, v.max() + 3 * bw
    edges = np.linspace(lo, hi, n + 1)
    counts, _ = np.histogram(v, edges)
    centers = 0.5 * (edges[1:] + edges[:-1])
    dx = edges[1] - edges[0]
    m = int(min(n, np.ceil(4 * bw / dx)))
    t = np.arange(-m, m + 1) * dx
    kernel = np.exp(-0.5 * (t / bw) ** 2)
    # 'full' sliced to the grid: 'same' returns as many points as the longer input, and the kernel is longer than
    # the grid when the values span less than about two bandwidths (all equal, for one).
    dens = np.convolve(counts, kernel, mode='full')[m:m + n]
    dens /= dens.sum() * dx
    return centers, dens


def plot_kde(ax, d, ser, ycols):
    for label, key, v in _dist_groups(d, ycols):
        st = ser.next(key, label)
        x, y = kde_curve(v)
        if d.spec['style']['fill']:
            ax.fill_between(x, y, color=st['color'], alpha=0.25 * st['alpha'], linewidth=0)
        ax.plot(x, y, color=st['color'], lw=st['linewidth'], ls=st['linestyle'], alpha=st['alpha'], label=st['label'])
    return d.lang['density']


def plot_ecdf(ax, d, ser, ycols):
    for label, key, v in _dist_groups(d, ycols):
        st = ser.next(key, label)
        v = np.sort(np.asarray(v, dtype=float))
        ax.step(v, np.arange(1, v.size + 1) / v.size, where='post', color=st['color'], lw=st['linewidth'],
                ls=st['linestyle'], alpha=st['alpha'], label=st['label'])
    return d.lang['probability']


def _set_category_ticks(ax, labels, positions):
    ax.set_xticks(positions, labels)
    ax.minorticks_off()


def plot_box(ax, d, ser, ycols):
    groups = _dist_groups(d, ycols)
    data = [np.asarray(v, dtype=float) for _, _, v in groups]
    styles = [ser.next(k, lab) for lab, k, _ in groups]
    kw = dict(patch_artist=True, widths=0.6, showfliers=bool(d.spec['style']['show_fliers']),
              medianprops={'color': 'black', 'linewidth': 1.0},
              flierprops={'marker': 'o', 'markersize': 2.5, 'markerfacecolor': 'none', 'markeredgewidth': 0.6})
    bp = ax.boxplot(data, **kw)
    for patch, st in zip(bp['boxes'], styles):
        patch.set(facecolor=mcolors.to_rgba(st['color'], 0.55 * st['alpha']), edgecolor='black', linewidth=0.7)
    _set_category_ticks(ax, [lab for lab, _, _ in groups], np.arange(1, len(groups) + 1))
    return 'nolegend'


def plot_violin(ax, d, ser, ycols):
    groups = _dist_groups(d, ycols)
    data = [np.asarray(v, dtype=float) for _, _, v in groups]
    styles = [ser.next(k, lab) for lab, k, _ in groups]
    parts = ax.violinplot(data, showmedians=True, showextrema=True, widths=0.75)
    for body, st in zip(parts['bodies'], styles):
        body.set(facecolor=st['color'], edgecolor='black', alpha=0.6 * st['alpha'], linewidth=0.6)
    for key in ('cmedians', 'cmins', 'cmaxes', 'cbars'):
        if key in parts:
            parts[key].set(color='black', linewidth=0.8)
    _set_category_ticks(ax, [lab for lab, _, _ in groups], np.arange(1, len(groups) + 1))
    return 'nolegend'


def plot_strip(ax, d, ser, ycols, swarm=False):
    import seaborn as sns
    groups = _dist_groups(d, ycols)
    long = pd.DataFrame({'g': np.concatenate([[lab] * len(v) for lab, _, v in groups]),
                         'v': np.concatenate([np.asarray(v, dtype=float) for _, _, v in groups])})
    styles = [ser.next(k, lab) for lab, k, _ in groups]
    fn = sns.swarmplot if swarm else sns.stripplot
    kw = {} if swarm else {'jitter': 0.25}
    fn(data=long, x='g', y='v', hue='g', ax=ax, palette=[s['color'] for s in styles], legend=False,
       size=d.spec['style']['markersize'], alpha=styles[0]['alpha'], **kw)
    ax.set_xlabel('')
    ax.set_ylabel('')
    ax.minorticks_off()
    return 'nolegend'


def plot_pie(ax, d, ser, ycols):
    table, _ = _aggregate(d, ycols[:1])
    vals = pd.to_numeric(table.iloc[:, 0], errors='coerce').fillna(0).to_numpy()
    if np.any(vals < 0):
        raise SpecError('A pie chart needs non-negative values.')
    labels = [str(c) for c in table.index]
    styles = [ser.next(f'{table.columns[0]}::{c}', c) for c in labels]
    _, names, shares = ax.pie(vals, labels=labels, colors=[s['color'] for s in styles], autopct='%1.1f%%', startangle=90,
                              counterclock=False, wedgeprops={'edgecolor': 'white', 'linewidth': 0.8},
                              textprops={'fontsize': d.spec['text']['tick_size']})
    for label, name, share in zip(labels, names, shares):      # each slice's name and share can be dragged
        _move_text(ax.figure, name, f'pie.name:{label}', d.spec)
        _move_text(ax.figure, share, f'pie.share:{label}', d.spec)
    ax.set_aspect('equal')
    return 'nolegend'


def _grid_from_xyz(d):
    spec = d.spec
    if not (spec['x'] and spec['y'] and spec['z']):
        return None
    frame = d.df[[spec['x'], spec['y'][0], spec['z']]].dropna()
    return frame.pivot_table(index=spec['y'][0], columns=spec['x'], values=spec['z'], aggfunc=spec['style']['agg'] or 'mean')


def _matrix_grid(d, ycols):
    """(Z, xs, ys) of a table in matrix layout (piplotter.matrices: the first column the y of each row, the other
    columns named by their x), or None when the figure's columns are not one. X, as mapped, is the column of row
    coordinates; with fewer than two Y columns chosen, every number-named column is the matrix."""
    spec = d.spec
    if spec['z']:
        return None
    ycol = spec['x'] if spec['x'] and spec['x'] in d.df.columns and pd.api.types.is_numeric_dtype(d.df[spec['x']]) \
        else None
    cols = [c for c in ycols if c != ycol] if len(ycols) >= 2 else matrices.matrix_columns(d.df, exclude=[ycol] if ycol else ())
    if len(cols) < 2 or any(matrices.coordinate(c) is None for c in cols):
        return None
    if ycol is None and spec['x']:
        return None                                  # rows named by a text column: a labelled heat map instead
    return matrices.from_wide(d.df, ycol, cols)


def _is_matrix(df):
    return matrices.is_matrix(df)


def _matrix_image(ax, Z, xs, ys, cmap, vmin, vmax):
    """A matrix on numeric axes: an image when its x and y are evenly spaced (fast, also for photographs),
    else cells centred on each (x, y)."""
    if len(xs) > 1 and len(ys) > 1 and matrices.evenly_spaced(xs) and matrices.evenly_spaced(ys):
        dx, dy = (xs[-1] - xs[0]) / (len(xs) - 1), (ys[-1] - ys[0]) / (len(ys) - 1)
        return ax.imshow(Z, origin='lower', aspect='auto', cmap=cmap, vmin=vmin, vmax=vmax, interpolation=_matrix_interp(Z),
                         extent=(xs[0] - dx / 2, xs[-1] + dx / 2, ys[0] - dy / 2, ys[-1] + dy / 2))
    return ax.pcolormesh(xs, ys, Z, cmap=cmap, vmin=vmin, vmax=vmax, shading='nearest')


def _annotate(ax, mat, fmt='{:.2g}'):
    finite = mat[np.isfinite(mat)]
    if not finite.size:
        return
    mid = (finite.min() + finite.max()) / 2
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            if np.isfinite(mat[i, j]):
                im_color = 'white' if mat[i, j] < mid else 'black'
                ax.text(j, i, fmt.format(mat[i, j]), ha='center', va='center', fontsize='x-small', color=im_color)


def plot_heatmap(ax, d, ser, ycols):
    spec = d.spec
    vmin, vmax = _num(spec['style']['vmin']), _num(spec['style']['vmax'])
    grid = _grid_from_xyz(d)
    if grid is not None:
        mat = grid.to_numpy(dtype=float)
        xs, ys = grid.columns, grid.index
        numeric_axes = pd.api.types.is_numeric_dtype(xs) and pd.api.types.is_numeric_dtype(ys)
        if numeric_axes:
            m = ax.pcolormesh(np.asarray(xs, dtype=float), np.asarray(ys, dtype=float), mat, cmap=get_cmap(spec),
                              shading='nearest', vmin=vmin, vmax=vmax)
            return m, spec['z']
        m = ax.imshow(mat, aspect='auto', cmap=get_cmap(spec), vmin=vmin, vmax=vmax, origin='lower',
                      interpolation=_matrix_interp(mat))
        _label_matrix_axes(ax, [str(c) for c in xs], [str(r) for r in ys])
        if spec['style']['annotate'] and mat.size <= 600:
            _annotate(ax, mat)
        return m, spec['z']
    matrix = _matrix_grid(d, ycols)
    if matrix is not None:                          # a matrix (an image): numeric x and y
        Z, xs, ys = matrix
        m = _matrix_image(ax, Z, xs, ys, get_cmap(spec), vmin, vmax)
        ax._pp_matrix = True
        return m, d.lang['value']
    cols = ycols or [c for c in d.df.columns if pd.api.types.is_numeric_dtype(d.df[c]) and c != spec['x']]
    mat = _float_matrix(d.df[cols])
    m = ax.imshow(mat, aspect='auto', cmap=get_cmap(spec), vmin=vmin, vmax=vmax, interpolation=_matrix_interp(mat))
    rows = d.col(spec['x']).astype(str).tolist() if spec['x'] else None
    _label_matrix_axes(ax, cols, rows)
    if spec['style']['annotate'] and mat.size <= 600:
        _annotate(ax, mat)
    return m, d.lang['value']


def _float_matrix(frame):
    """Columns as a float matrix; text that is not a number becomes NaN."""
    if not all(isinstance(t, np.dtype) and t.kind in 'iuf' for t in frame.dtypes):
        frame = frame.apply(pd.to_numeric, errors='coerce')
    return frame.to_numpy(dtype=float)


def _matrix_interp(mat):
    """Nearest-neighbour cells, unless the matrix has more rows or columns than the figure has pixels."""
    return 'antialiased' if max(mat.shape) > SMOOTH_MATRIX else 'nearest'


def corr_columns(df, ycols):
    """Columns of a correlation matrix: the chosen ones, or else every numeric column."""
    cols = ycols if len(ycols) >= 2 else [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    if len(cols) < 2:
        raise SpecError('A correlation matrix needs at least two numeric columns.')
    if len(cols) > MAX_CORR_COLUMNS:
        raise SpecError(f'A correlation matrix of {len(cols):,} columns has more cells than the figure has '
                        f'pixels: choose at most {MAX_CORR_COLUMNS:,} columns (a block), or draw a heat map.',
                        'corr_too_many', n=len(cols), max=MAX_CORR_COLUMNS)
    return cols


# Coefficients of a correlation matrix (style corr_method) and the fewest pairs of values a cell needs: a pair of
# columns with fewer values in common is left empty ("—"), as in the Correlation analysis, never drawn as 0.
CORR_METHODS = {'pearson': 'Pearson r', 'spearman': 'Spearman ρ', 'kendall': 'Kendall τ'}
MIN_CORR_PAIRS = 3


def corr_method(spec):
    """The coefficient a correlation matrix shows (style corr_method), Pearson when not one of CORR_METHODS."""
    m = ((spec or {}).get('style') or {}).get('corr_method')
    return m if m in CORR_METHODS else 'pearson'


def corr_matrix(frame, method='pearson'):
    """The correlation coefficient between the columns (Pearson r, Spearman ρ or Kendall τ-b), like pandas and SciPy:
    each pair of columns on the rows where both values are present, NaN when they share fewer than MIN_CORR_PAIRS.
    With nothing missing, Pearson (and Spearman, Pearson of the ranks) by NumPy's BLAS version, much faster on
    thousands of columns."""
    method = method if method in CORR_METHODS else 'pearson'
    mat = _float_matrix(frame)
    if method == 'kendall' or np.isnan(mat).any() or mat.shape[0] < MIN_CORR_PAIRS:
        return pd.DataFrame(mat).corr(method=method, min_periods=MIN_CORR_PAIRS).to_numpy()
    if method == 'spearman':
        mat = pd.DataFrame(mat).rank().to_numpy()          # average ranks of tied values, as scipy.stats.spearmanr
    with np.errstate(divide='ignore', invalid='ignore'), warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)              # constant columns: r is NaN
        return np.atleast_2d(np.corrcoef(mat, rowvar=False))


def _root_figure(ax):
    """The whole figure of an axes: in a layout ax.figure is a SubFigure, without a size or drawing of its own
    (ax.get_figure(root=True) needs matplotlib 3.10)."""
    fig = ax.figure
    return fig.figure if isinstance(fig, SubFigure) else fig


def _label_matrix_axes(ax, xlabels, ylabels):
    """Row and column names as tick labels: all of them for a small matrix, else as many as fit."""
    from matplotlib.font_manager import FontProperties
    # Size of the axes in points (in a layout ax.figure is a SubFigure, which has no size of its own).
    width, height = ax.get_window_extent().size * 72 / _root_figure(ax).dpi

    def thin(labels, room, each):
        most = len(labels) if len(labels) <= 15 else max(2, min(25, int(room / each)))
        step = max(1, int(np.ceil(len(labels) / most)))
        return np.arange(0, len(labels), step), [labels[i] for i in range(0, len(labels), step)]
    if xlabels is not None:
        size = FontProperties(size=matplotlib.rcParams['xtick.labelsize']).get_size_in_points()
        slanted = max((len(s) for s in xlabels), default=0) > 3
        p, l = thin(xlabels, width, size * (1.8 if slanted else 0.7 * max((len(s) for s in xlabels), default=1) + 1))
        ax.set_xticks(p, l, rotation=45 if slanted else 0, ha='right' if slanted else 'center')
    if ylabels is not None:
        size = FontProperties(size=matplotlib.rcParams['ytick.labelsize']).get_size_in_points()
        p, l = thin(ylabels, height, size * 1.5)
        ax.set_yticks(p, l)
    ax.minorticks_off()


def plot_corr(ax, d, ser, ycols):
    cols = corr_columns(d.df, ycols)
    method = corr_method(d.spec)
    c = corr_matrix(d.df[cols], method)
    cmap = matplotlib.colormaps['RdBu_r' if not d.spec['style']['cmap_reverse'] else 'RdBu']
    m = ax.imshow(c, cmap=cmap, vmin=-1, vmax=1, interpolation=_matrix_interp(c))
    _label_matrix_axes(ax, cols, cols)
    if len(cols) <= 15:
        for i in range(len(cols)):
            for j in range(len(cols)):
                v = c[i, j]
                ax.text(j, i, f'{v:.2f}' if np.isfinite(v) else '—', ha='center', va='center', fontsize='x-small',
                        color='white' if np.isfinite(v) and abs(v) > 0.6 else 'black')
    return m, f'{d.lang["correlation"]} ({CORR_METHODS[method]})'


def plot_contour(ax, d, ser, ycols):
    spec = d.spec
    levels = int(spec['style']['levels'])
    cmap = get_cmap(spec)
    vmin, vmax = _num(spec['style']['vmin']), _num(spec['style']['vmax'])
    matrix = _matrix_grid(d, ycols)
    if matrix is not None:                          # a matrix: its own grid
        Z, xs, ys = matrix
        X, Y = np.meshgrid(xs, ys)
        m = ax.contourf(X, Y, Z, levels=levels, cmap=cmap, vmin=vmin, vmax=vmax)
        if spec['style']['contour_lines']:
            ax.contour(X, Y, Z, levels=levels, colors='black', linewidths=0.4, alpha=0.6)
        ax._pp_matrix = True
        return m, d.lang['value']
    if not (spec['x'] and ycols and spec['z']):
        raise SpecError('A contour plot needs X, Y and Z columns.')
    grid = _grid_from_xyz(d)
    if grid is not None and grid.notna().all().all() and grid.size >= 4 and grid.shape[0] > 1 and grid.shape[1] > 1:
        X, Y = np.meshgrid(np.asarray(grid.columns, dtype=float), np.asarray(grid.index, dtype=float))
        Z = grid.to_numpy(dtype=float)
        m = ax.contourf(X, Y, Z, levels=levels, cmap=cmap, vmin=vmin, vmax=vmax)
        if spec['style']['contour_lines']:
            ax.contour(X, Y, Z, levels=levels, colors='black', linewidths=0.4, alpha=0.6)
    else:
        frame = d.df[[spec['x'], ycols[0], spec['z']]].apply(pd.to_numeric, errors='coerce').dropna()
        if len(frame) < 4:
            raise SpecError('Not enough points for a contour plot.')
        x, y, z = (frame.iloc[:, i].to_numpy() for i in range(3))
        m = ax.tricontourf(x, y, z, levels=levels, cmap=cmap, vmin=vmin, vmax=vmax)
        if spec['style']['contour_lines']:
            ax.tricontour(x, y, z, levels=levels, colors='black', linewidths=0.4, alpha=0.6)
    return m, spec['z']


def plot_hexbin(ax, d, ser, ycols):
    if not ycols:
        raise SpecError('Choose a Y column.')
    x, y, _ = d.xy(ycols[0])
    m = ax.hexbin(x.astype(float), y.astype(float), gridsize=int(d.spec['style']['gridsize']),
                  cmap=get_cmap(d.spec), mincnt=1, linewidths=0.1)
    return m, d.lang['count']


def plot_hist2d(ax, d, ser, ycols):
    if not ycols:
        raise SpecError('Choose a Y column.')
    x, y, _ = d.xy(ycols[0])
    *_, m = ax.hist2d(x.astype(float), y.astype(float), bins=int(d.spec['style']['bins']), cmap=get_cmap(d.spec),
                      cmin=1, density=bool(d.spec['style']['density']))
    return m, d.lang['density'] if d.spec['style']['density'] else d.lang['count']


def plot_polar(ax, d, ser, ycols):
    deg = d.spec['style']['polar_degrees']
    _xy_loop(ax, d, ser, ycols, lambda x, y, st, sub: ax.plot(
        np.deg2rad(x.astype(float)) if deg else x, y, color=st['color'], lw=st['linewidth'], ls=st['linestyle'],
        marker=st['marker'], ms=st['markersize'], alpha=st['alpha'], label=st['label']))


# ------------------------------------------------------------------ 3D
def plot_surface3d(ax, d, ser, ycols):
    """Surface z(x, y): from X, Y, Z columns forming a grid (as for contour), else triangulated."""
    spec = d.spec
    matrix = _matrix_grid(d, ycols)
    if matrix is None and not (spec['x'] and ycols and spec['z']):
        raise SpecError('A 3D surface needs X, Y and Z columns.')
    cmap = get_cmap(spec)
    vmin, vmax = _num(spec['style']['vmin']), _num(spec['style']['vmax'])
    grid = _grid_from_xyz(d)
    color = ser.next('surface', spec['z'] or d.lang['value'])['color']
    if matrix is not None:
        Z, xs, ys = matrix
        grid = pd.DataFrame(Z, index=ys, columns=xs)
        ax._pp_matrix = True
    if grid is not None and grid.shape[0] > 1 and grid.shape[1] > 1 and (matrix is not None or grid.notna().all().all()):
        X, Y = np.meshgrid(np.asarray(grid.columns, dtype=float), np.asarray(grid.index, dtype=float))
        Z = grid.to_numpy(dtype=float)
        if spec['style']['wireframe']:
            w = ax.plot_wireframe(X, Y, Z, axlim_clip=True, color=color, linewidth=float(spec['style']['linewidth']) * 0.5)
            w._pp_mesh = ('wire', X, Y, Z)                   # for the rotatable preview (view3d)
            return 'nolegend'
        m = ax.plot_surface(X, Y, Z, axlim_clip=True, cmap=cmap, vmin=vmin, vmax=vmax, linewidth=0, antialiased=True,
                            rcount=min(Z.shape[0], 200), ccount=min(Z.shape[1], 200))
        m._pp_mesh = ('grid', X, Y, Z)
    else:
        frame = d.df[[spec['x'], ycols[0], spec['z']]].apply(pd.to_numeric, errors='coerce').dropna()
        if len(frame) < 4:
            raise SpecError('Not enough points for a 3D surface.')
        x, y, z = (frame.iloc[:, i].to_numpy() for i in range(3))
        if spec['style']['wireframe']:
            w = ax.plot_trisurf(x, y, z, axlim_clip=True, color='none', edgecolor=color, linewidth=float(spec['style']['linewidth']) * 0.4)
            w._pp_mesh = ('triwire', x, y, z)
            return 'nolegend'
        m = ax.plot_trisurf(x, y, z, axlim_clip=True, cmap=cmap, vmin=vmin, vmax=vmax, linewidth=0, antialiased=True)
        m._pp_mesh = ('tri', x, y, z)
    return m, spec['z']


def plot_scatter3d(ax, d, ser, ycols):
    """Points (x, y, z), one colour per Y column and group; 'connect' joins them in order (a 3D line)."""
    spec = d.spec
    z = spec['z']
    if not (spec['x'] and ycols and z):
        raise SpecError('A 3D scatter needs X, Y and Z columns.')
    connect = bool(spec['style']['connect'])

    def draw(x, y, st, sub):
        zz = d.numeric(z, sub).to_numpy(dtype=float)
        if connect:
            ax.plot(x, y, zz, axlim_clip=True, color=st['color'], ls=st['linestyle'], lw=st['linewidth'], marker=st['marker'] or None,
                    ms=st['markersize'], alpha=st['alpha'], label=st['label'])
        else:
            ax.scatter(x, y, zz, axlim_clip=True, color=st['color'], s=st['markersize'] ** 2, marker=st['marker'] or 'o',
                       alpha=st['alpha'], linewidths=0, label=st['label'], depthshade=True)
    _xy_loop(ax, d, ser, ycols, draw)


def plot_waterfall(ax, d, ser, ycols):
    """Each Y column (e.g. a spectrum at one time) as a curve at its own depth: the column's value when
    every name is a number (times, temperatures…), else its position."""
    if not ycols:
        raise SpecError('Choose the Y columns (one curve each).')
    try:
        depth = [float(str(c).replace(',', '.')) for c in ycols]
        numeric = True
    except ValueError:
        depth, numeric = list(range(len(ycols))), False
    for pos, ycol in zip(depth, ycols):
        x, y, _ = d.xy(ycol)
        if not len(x):
            continue
        st = ser.next(d.key_prefix + ycol, _label(d, ycol, False))
        ax.plot(x.astype(float), np.full(len(x), pos, dtype=float), y.astype(float), axlim_clip=True, color=st['color'],
                ls=st['linestyle'], lw=st['linewidth'], alpha=st['alpha'], label=st['label'])
    if not numeric:
        step = max(1, int(np.ceil(len(ycols) / 8)))
        ax.set_yticks(depth[::step], [str(c) for c in ycols[::step]])


def _style_axes3d(ax, spec, kind):
    """3D axes: view angle, grid, tick direction, limits on the three axes."""
    st, a = spec['style'], spec['axes']
    ax.view_init(elev=float(_num(st['elev']) if _num(st['elev']) is not None else 25),
                 azim=float(_num(st['azim']) if _num(st['azim']) is not None else -60))
    ax.grid(a['grid'] != 'none')
    ax.tick_params(which='both', direction=a['tick_direction'], pad=1)
    for get, setter in (('x', ax.set_xlim), ('y', ax.set_ylim), ('z', ax.set_zlim)):
        lo, hi = _num(a.get(f'{get}min')), _num(a.get(f'{get}max'))
        if lo is not None or hi is not None:
            setter(lo, hi)
    if a['invert_x']:
        ax.invert_xaxis()
    if a['invert_y']:
        ax.invert_yaxis()
    ax.set_box_aspect(None, zoom=0.88)                    # room for the tick labels inside the figure


PLOTTERS = {
    'line': plot_line, 'scatter': plot_scatter, 'step': plot_step, 'area': plot_area, 'stem': plot_stem,
    'errorbar': plot_errorbar, 'regression': plot_regression, 'polar': plot_polar,
    'bar': plot_bar, 'barh': lambda ax, d, s, y: plot_bar(ax, d, s, y, horizontal=True),
    'box': plot_box, 'violin': plot_violin, 'strip': plot_strip,
    'swarm': lambda ax, d, s, y: plot_strip(ax, d, s, y, swarm=True), 'pie': plot_pie,
    'hist': plot_hist, 'kde': plot_kde, 'ecdf': plot_ecdf,
    'heatmap': plot_heatmap, 'contour': plot_contour, 'hexbin': plot_hexbin, 'hist2d': plot_hist2d,
    'corr': plot_corr,
    'surface3d': plot_surface3d, 'scatter3d': plot_scatter3d, 'waterfall': plot_waterfall,
}


# ------------------------------------------------------------------ figure assembly
def _rc(spec):
    t, a = spec['text'], spec['axes']
    rc = {
        'font.size': float(t['size']), 'axes.titlesize': float(t['title_size']),
        'axes.labelsize': float(t['label_size']), 'xtick.labelsize': float(t['tick_size']),
        'ytick.labelsize': float(t['tick_size']), 'legend.fontsize': float(t['legend_size']),
        'mathtext.fontset': t['mathtext'] or 'dejavusans', 'mathtext.default': 'regular',
        'axes.linewidth': float(a['linewidth']), 'xtick.major.width': float(a['linewidth']),
        'ytick.major.width': float(a['linewidth']), 'xtick.minor.width': float(a['linewidth']) * 0.75,
        'ytick.minor.width': float(a['linewidth']) * 0.75,
        'xtick.major.size': 3.5, 'ytick.major.size': 3.5, 'xtick.minor.size': 2, 'ytick.minor.size': 2,
        'pdf.fonttype': 42, 'ps.fonttype': 42, 'svg.fonttype': 'none',   # editable text in Illustrator/Inkscape
        'axes.unicode_minus': True, 'text.usetex': False,
        'figure.constrained_layout.h_pad': 0.03, 'figure.constrained_layout.w_pad': 0.03,
    }
    if t.get('font'):
        rc['font.family'] = 'sans-serif'
        fam = [t['font'], 'DejaVu Sans']
        serif = any(k in t['font'].lower() for k in ('times', 'serif', 'georgia', 'garamond', 'palatino', 'cambria',
                                                      'computer modern', 'cmu', 'stix'))
        if serif and 'sans' not in t['font'].lower():
            rc['font.family'] = 'serif'
            rc['font.serif'] = [t['font'], 'DejaVu Serif']
        else:
            rc['font.sans-serif'] = fam
    return rc


def style_context(spec):
    info = catalog.STYLES.get(spec['style']['base'], catalog.STYLES['publication'])
    if 'scienceplots' in info['requires']:
        import scienceplots  # noqa: F401  (registers the styles)
    return mstyle.context(info['base'])


def _style_axes(ax, spec, kind, twin=None, category_x=False, category_y=False):
    a = spec['axes']
    if kind in ('pie',):
        return
    direction = a['tick_direction']
    mirror = a['mirror_ticks'] and a['spines'] == 'box'
    ax.tick_params(which='both', direction=direction, top=mirror and kind != 'polar',
                   right=mirror and twin is None and kind != 'polar')
    if a['minor_ticks'] and kind not in ('heatmap', 'corr', 'polar', 'pie'):
        ax.minorticks_on()
        if category_x:
            ax.xaxis.set_minor_locator(ticker.NullLocator())
        if category_y:
            ax.yaxis.set_minor_locator(ticker.NullLocator())
    elif not a['minor_ticks']:
        ax.minorticks_off()
    if kind != 'polar':
        if a['spines'] == 'open':
            ax.spines['top'].set_visible(False)
            if twin is None:
                ax.spines['right'].set_visible(False)
        elif a['spines'] == 'none':
            for s in ax.spines.values():
                s.set_visible(False)
    grid = a['grid']
    if grid in ('major', 'both'):
        ax.grid(True, which='major', linewidth=0.5, alpha=0.5)
        if grid == 'both':
            ax.grid(True, which='minor', linewidth=0.3, alpha=0.25)
    elif grid == 'none':
        ax.grid(False, which='both')


def _apply_limits(ax, spec, xlike, kind):
    a = spec['axes']
    if kind not in ('pie', 'corr', 'polar'):
        for axis, scale in (('x', a['xscale']), ('y', a['yscale'])):
            if scale and scale != 'linear':
                (ax.set_xscale if axis == 'x' else ax.set_yscale)(scale)
    xmin, xmax = a['xmin'], a['xmax']
    if xlike is not None and pd.api.types.is_datetime64_any_dtype(xlike):
        conv = lambda v: pd.Timestamp(v) if v not in (None, '') else None  # noqa: E731
    else:
        conv = _num
    # min and max are the lower and the upper value: an axis the plot itself draws reversed (an image's
    # rows from the top) stays reversed.
    try:
        lo, hi = conv(xmin), conv(xmax)
        if lo is not None or hi is not None:
            flipped = ax.xaxis_inverted()
            ax.set_xlim(left=lo, right=hi)
            if flipped != ax.xaxis_inverted():
                ax.invert_xaxis()
    except (ValueError, TypeError):
        pass
    lo, hi = _num(a['ymin']), _num(a['ymax'])
    if lo is not None or hi is not None:
        flipped = ax.yaxis_inverted()
        ax.set_ylim(bottom=lo, top=hi)
        if flipped != ax.yaxis_inverted():
            ax.invert_yaxis()
    elif (xmin not in (None, '') or xmax not in (None, '')) and kind in Y_FIT_KINDS:
        _fit_y_to_view(ax)
    if a['invert_x']:
        ax.invert_xaxis()
    if a['invert_y']:
        ax.invert_yaxis()
    if a['aspect'] == 'equal' and kind != 'pie':
        ax.set_aspect('equal', adjustable='datalim')
    _apply_breaks(ax, spec, kind)
    if a['sci'] and kind not in ('pie', 'heatmap', 'corr'):
        for axis, scale in (('x', a['xscale']), ('y', a['yscale'])):
            if scale == 'linear':
                try:
                    ax.ticklabel_format(axis=axis, style='sci', scilimits=(-3, 3), useMathText=True)
                except AttributeError:
                    pass
    if a['xrotation']:
        for lab in ax.get_xticklabels():
            lab.set_rotation(float(a['xrotation']))
            lab.set_ha('right' if 0 < float(a['xrotation']) < 90 else 'center')


Y_FIT_KINDS = {'line', 'scatter', 'step', 'errorbar', 'stem', 'regression', 'area'}

# ------------------------------------------------------------------ axis breaks
# A break leaves out a range of an axis (e.g. the empty stretch between a cluster of low values and one very high
# bar): the range shrinks to a narrow gap marked // on the frame, the two sides keep the same scale. It is a
# compression of one axis, not separate axes, so curves, layers, reference lines, insets and clicks all still work.
BREAK_GAP = 0.03                    # width of each gap, as a fraction of the part of the axis that is shown
NO_BREAK_KINDS = {'pie', 'polar', 'corr', 'pairplot', 'heatmap', 'hist2d', 'hexbin', 'contour'}
CATEGORY_X_KINDS = {'bar', 'box', 'violin', 'strip', 'swarm'}


def parse_breaks(value):
    """The ranges an axis leaves out, [(lo, hi), …] sorted and merged, from '12 – 95', '12..95; 200..300',
    [12, 95] or [[12, 95], [200, 300]]; dates ('2024-03-01 – 2024-05-01') become Matplotlib date numbers."""
    if value in (None, '', []):
        return []
    pairs = []
    if isinstance(value, str):
        for part in re.split(r'[;\n]', value):
            part = part.strip()
            if not part:
                continue
            m = re.fullmatch(r'([-+]?[\d.,]+(?:e[-+]?\d+)?)\s*-\s*([-+]?[\d.,]+(?:e[-+]?\d+)?)', part, re.I)  # 12-95
            ends = m.groups() if m else re.split(r'\s*(?:…|\.\.\.?|–|—|\bto\b)\s*|\s+-\s+', part, maxsplit=1)
            if len(ends) == 2:
                pairs.append(ends)
    elif isinstance(value, (list, tuple)) and len(value) == 2 and not isinstance(value[0], (list, tuple)):
        pairs = [value]
    elif isinstance(value, (list, tuple)):
        pairs = [p for p in value if isinstance(p, (list, tuple)) and len(p) == 2]
    cuts = []
    for a, b in pairs:
        a, b = _ref_value(a), _ref_value(b)
        if a is not None and b is not None and a != b:
            cuts.append(tuple(sorted((a, b))))
    merged = []
    for a, b in sorted(cuts):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged


def break_functions(cuts, gap):
    """Forward and inverse of the compressed axis: each cut (lo, hi) shrinks to a width gap, values past it move
    back by (hi − lo − gap); monotonic and exact both ways, so Matplotlib can draw, pick and zoom on it."""
    cuts = [(float(a), float(b)) for a, b in cuts]
    starts = []
    for a, b in cuts:
        starts.append(a - sum(min(max(a - c, 0.0), d - c) * (1 - gap / (d - c)) for c, d in cuts if c < a))

    def fwd(v):
        v = np.asarray(v, float)
        out = v.copy()
        for a, b in cuts:
            out = out - np.clip(v - a, 0.0, b - a) * (1 - gap / (b - a))
        return out

    def inv(u):
        u = np.asarray(u, float)
        out = u.copy()
        for (a, b), s in zip(cuts, starts):
            out = out + np.clip(u - s, 0.0, gap) * ((b - a) / gap - 1)
        return out
    return fwd, inv


def parse_break_scale(value, n):
    """Relative lengths of the n sides of a broken axis ('1:3', '1 2 1', 'equal'), or None for the same scale on
    every side. Missing numbers count as 1, extra ones are left out."""
    text = str(value or '').strip().lower()
    if not text or text in ('same', 'stessa', 'uguale'):
        return None
    if text in ('equal', 'uguali', 'eq'):
        return [1.0] * n
    nums = []
    for tok in re.split(r'[:;,\s/]+', text):
        try:
            v = float(tok.replace(',', '.'))
        except ValueError:
            continue
        if math.isfinite(v) and v > 0:
            nums.append(v)
    if not nums:
        return None
    return (nums + [1.0] * n)[:n]


def knot_functions(xs, us):
    """Forward and inverse of a piecewise-linear axis through the knots (xs → us, both increasing), extended past
    the ends with the slope of the first and last pieces."""
    xs, us = np.asarray(xs, float), np.asarray(us, float)

    def through(a, b):
        def f(v):
            v = np.asarray(v, float)
            out = np.interp(v, a, b)
            lo, hi = v < a[0], v > a[-1]
            out = np.where(lo, b[0] + (v - a[0]) * (b[1] - b[0]) / (a[1] - a[0]), out)
            return np.where(hi, b[-1] + (v - a[-1]) * (b[-1] - b[-2]) / (a[-1] - a[-2]), out)
        return f
    return through(xs, us), through(us, xs)


def scaled_break_knots(lo, hi, cuts, gap, weights):
    """Knots of a broken axis whose sides take the given shares of its length (instead of the same scale): each
    side i is drawn weights[i] / Σ weights of the shown length, each gap stays gap wide."""
    segs = _segments(lo, hi, cuts)
    shown = sum(b - a for a, b in segs)
    total = sum(weights)
    xs, us, u = [segs[0][0]], [segs[0][0]], segs[0][0]
    for i, (a, b) in enumerate(segs):
        if i:
            u += gap
            xs.append(a)
            us.append(u)
        u += shown * weights[i] / total
        xs.append(b)
        us.append(u)
    return xs, us


def _segments(vmin, vmax, cuts):
    """The parts of [vmin, vmax] left between the cuts."""
    out, start = [], vmin
    for a, b in cuts:
        if a > start:
            out.append((start, min(a, vmax)))
        start = max(start, b)
    if start < vmax:
        out.append((start, vmax))
    return [(a, b) for a, b in out if b > a]


class _GapLocator(ticker.Locator):
    """Ticks of each side of the breaks on their own, as many as the side's share of the axis, none in a gap or
    right against it (their labels would collide across the narrow gap)."""

    def __init__(self, base, cuts, gap, fwd=None):
        self.base, self.cuts, self.gap = base, cuts, gap
        self.fwd = fwd or break_functions(cuts, gap)[0]          # data → length along the drawn axis

    def set_axis(self, axis):
        super().set_axis(axis)
        self.base.set_axis(axis)

    def __call__(self):
        return self.tick_values(*self.axis.get_view_interval())

    def _label_size(self, date):
        """Length of the axis and the room a tick label takes along it, in points."""
        from matplotlib.font_manager import FontProperties
        axis, ax = self.axis, self.axis.axes
        horizontal = axis is ax.xaxis
        box = ax.get_window_extent()
        length = (box.width if horizontal else box.height) * 72 / _root_figure(ax).dpi
        size = FontProperties(size=matplotlib.rcParams['xtick.labelsize' if horizontal else 'ytick.labelsize']) \
            .get_size_in_points()
        if not horizontal:
            return length, size
        chars = 10 if date else 5                # '2024-03-01'; '−12.5'
        return length, chars * 0.6 * size

    def tick_values(self, vmin, vmax):
        vmin, vmax = sorted((float(vmin), float(vmax)))
        segs = _segments(vmin, vmax, self.cuts)
        if not segs or self.axis is None:
            return np.array([])
        fwd = lambda v: float(self.fwd([v])[0])                   # noqa: E731
        drawn = [fwd(b) - fwd(a) for a, b in segs]                 # each side's length as drawn
        total = sum(drawn)
        date = isinstance(self.base, mdates.DateLocator)
        length, label = self._label_size(date)
        n = max(2, min(9, int(length / (label + 12)) if date else self.axis.get_tick_space()))
        # No tick so close to a gap that its label would reach over it (along the drawn axis).
        room = (label / 2 + 1.5) / max(length, 1.0) * (fwd(vmax) - fwd(vmin))
        out = []
        for (a, b), part in zip(segs, drawn):
            k = max(2, round(n * part / total))
            if date:
                ticks = mdates.AutoDateLocator(tz=self.base.tz, minticks=max(2, k - 1), maxticks=k + 1).tick_values(
                    mdates.num2date(a), mdates.num2date(b))
            else:
                ticks = ticker.MaxNLocator(nbins=k, steps=[1, 2, 2.5, 5, 10]).tick_values(a, b)
            eps = 1e-9 * (b - a)
            ticks = [float(t) for t in ticks if a - eps <= t <= b + eps]
            near = lambda t: any(abs(fwd(t) - fwd(c)) < room for cut in self.cuts for c in cut)  # noqa: E731
            kept = [t for t in ticks if not near(t)]
            if not kept and ticks:                # a short side keeps its tick farthest from the gaps
                kept = [max(ticks, key=lambda t: min(abs(t - c) for cut in self.cuts for c in cut))]
            out += kept
        if date and isinstance(self.base, mdates.AutoDateLocator):
            a, b = max(segs, key=lambda s: s[1] - s[0])
            self.base.get_locator(mdates.num2date(a), mdates.num2date(b))    # the unit its date formatter shows
        return np.array(sorted(set(out)))


class _GapMinorLocator(ticker.Locator):
    """Minor ticks between the major ticks of each side (none when minor ticks are off, or on dates)."""

    def __init__(self, base, cuts):
        self.base, self.cuts = base, cuts

    def __call__(self):
        if isinstance(self.base, (ticker.NullLocator, mdates.DateLocator)):
            return []
        majors = sorted(self.axis.get_majorticklocs())
        out = []
        for a, b in _segments(*sorted(self.axis.get_view_interval()), self.cuts):
            m = [t for t in majors if a <= t <= b]
            if len(m) < 2:
                continue
            step = m[1] - m[0]
            mantissa = step / 10 ** np.floor(np.log10(step))
            minor = step / (5 if np.isclose(mantissa, 1) or np.isclose(mantissa, 5) or np.isclose(mantissa, 10) else 4)
            ticks = m[0] + minor * np.arange(np.ceil((a - m[0]) / minor), np.floor((b - m[0]) / minor) + 1)
            out += [float(t) for t in ticks if not np.any(np.isclose(t, m))]
        return out

    def tick_values(self, vmin, vmax):
        return self()


def _apply_breaks(ax, spec, kind):
    a = spec['axes']
    for name in ('x', 'y'):
        cuts = parse_breaks(a.get(f'{name}break'))
        if not cuts or kind in NO_BREAK_KINDS or (name == 'x' and kind in CATEGORY_X_KINDS) \
                or (name == 'y' and kind == 'barh'):
            continue
        axis = ax.xaxis if name == 'x' else ax.yaxis
        if axis.get_scale() != 'linear':
            continue
        lim = (ax.get_xlim if name == 'x' else ax.get_ylim)()
        lo, hi = sorted(lim)
        cuts = [(c, d) for c, d in cuts if c > lo and d < hi]         # only gaps inside the axis; past it, a limit
        shown = (hi - lo) - sum(d - c for c, d in cuts)
        gap = BREAK_GAP * shown
        cuts = [(c, d) for c, d in cuts if d - c > 2 * gap]
        if not cuts or shown <= 0:
            continue
        major, minor = axis.get_major_locator(), axis.get_minor_locator()
        fmt, minor_fmt = axis.get_major_formatter(), axis.get_minor_formatter()
        weights = parse_break_scale(a.get(f'{name}break_scale'), len(_segments(lo, hi, cuts)))
        knots = scaled_break_knots(lo, hi, cuts, gap, weights) if weights else None
        funcs = knot_functions(*knots) if knots else break_functions(cuts, gap)
        (ax.set_xscale if name == 'x' else ax.set_yscale)('function', functions=funcs)
        axis.set_major_locator(_GapLocator(major, cuts, gap, funcs[0]))
        axis.set_minor_locator(_GapMinorLocator(minor, cuts))
        axis.set_major_formatter(fmt)               # the scale's defaults would lose dates, sci notation…
        axis.set_minor_formatter(minor_fmt)
        (ax.set_xlim if name == 'x' else ax.set_ylim)(lim)
        axis._pp_break = {'cuts': [[float(c), float(d)] for c, d in cuts], 'gap': float(gap)}
        if knots:                                  # sides with scales of their own: the axis through these points
            axis._pp_break['knots'] = [[float(v) for v in knots[0]], [float(v) for v in knots[1]]]
        if name == 'x' or kind == 'barh':
            _split_lines(ax, name, cuts)
        _draw_break_marks(ax, name, cuts)


def _split_lines(ax, name, cuts):
    """A curve does not join its last point before a gap of x to its first one after it: that segment, squeezed
    into the gap, would look like a steep stretch of data. (Across a gap of y the curve does go on — a peak's
    flanks are real.)"""
    for line in ax.get_lines():
        try:
            x, y = np.asarray(line.get_xdata(orig=False), float), np.asarray(line.get_ydata(orig=False), float)
        except (TypeError, ValueError):
            continue
        if x.size < 2 or x.shape != y.shape or not line.get_transform().contains_branch(ax.transData):
            continue
        v = x if name == 'x' else y
        lo, hi = np.minimum(v[:-1], v[1:]), np.maximum(v[:-1], v[1:])
        cross = np.zeros(lo.size, bool)
        for c, d in cuts:
            cross |= (lo <= c) & (hi >= d)
        if cross.any():
            at = np.flatnonzero(cross) + 1
            line.set_data(np.insert(x, at, np.nan), np.insert(y, at, np.nan))


def _draw_break_marks(ax, name, cuts):
    """Each gap: the frame and whatever crosses it covered in the background colour, // on the frame at both
    edges. Added as plain artists, so they change no limits and are in no legend."""
    from matplotlib.lines import Line2D
    from matplotlib.patches import Rectangle
    from matplotlib.transforms import blended_transform_factory
    face = ax.get_facecolor()
    if face[3] == 0:
        face = _root_figure(ax).get_facecolor()
    if face[3] == 0:
        face = 'white'
    if name == 'x':
        tr = blended_transform_factory(ax.transData, ax.transAxes)
        sides = [s for s, sp in ((0, 'bottom'), (1, 'top')) if ax.spines[sp].get_visible()]
        spine = ax.spines['bottom']
        slash = [(-1, -2), (1, 2)]
    else:
        tr = blended_transform_factory(ax.transAxes, ax.transData)
        sides = [s for s, sp in ((0, 'left'), (1, 'right')) if ax.spines[sp].get_visible()]
        spine = ax.spines['left']
        slash = [(-2, -1), (2, 1)]
    color, lw = spine.get_edgecolor(), max(spine.get_linewidth(), 0.6)
    for c, d in cuts:
        box = ((c, -0.01), d - c, 1.02) if name == 'x' else ((-0.01, c), 1.02, d - c)
        ax.add_artist(Rectangle(*box, transform=tr, facecolor=face, edgecolor='none', zorder=3.5, clip_on=False))
        for pos in (c, d):
            for side in sides:
                xy = ([pos], [side]) if name == 'x' else ([side], [pos])
                ax.add_artist(Line2D(*xy, transform=tr, marker=slash, markersize=7, linestyle='none', color=color,
                                     markeredgecolor=color, markeredgewidth=lw, clip_on=False, zorder=4,
                                     label='_nolegend_'))


def _fit_y_to_view(ax):
    """With only the x range fixed (e.g. zoomed on one band of a spectrum), the y axis spans the data in that
    range rather than all of it, with Matplotlib's usual margin."""
    x0, x1 = sorted(ax.get_xlim())
    lo, hi = np.inf, -np.inf
    for line in ax.get_lines():
        xy = np.asarray(line.get_xydata(), dtype=float)
        if not line.get_visible() or not xy.size:
            continue
        y = xy[(xy[:, 0] >= x0) & (xy[:, 0] <= x1), 1]
        y = y[np.isfinite(y)]
        if ax.get_yscale() == 'log':
            y = y[y > 0]
        if y.size:
            lo, hi = min(lo, y.min()), max(hi, y.max())
    from matplotlib.collections import PathCollection
    for col in ax.collections:                    # scatter points
        offs = np.asarray(col.get_offsets(), dtype=float)
        if isinstance(col, PathCollection) and col.get_visible() and offs.ndim == 2 and offs.shape[1] == 2 and len(offs):
            y = offs[(offs[:, 0] >= x0) & (offs[:, 0] <= x1), 1]
            y = y[np.isfinite(y)]
            if y.size:
                lo, hi = min(lo, y.min()), max(hi, y.max())
    if not (np.isfinite(lo) and np.isfinite(hi)):
        return
    m = matplotlib.rcParams['axes.ymargin']
    if ax.get_yscale() == 'log':
        llo, lhi = np.log10(lo), np.log10(hi)
        span = (lhi - llo) or 1.0
        ax.set_ylim(10 ** (llo - m * span), 10 ** (lhi + m * span))
    else:
        span = (hi - lo) or (abs(hi) or 1.0)
        ax.set_ylim(lo - m * span, hi + m * span)


def _tag_legend(leg):
    leg._pp_id, leg._pp_field = 'legend', 'legend.title'


def _legend_fits(fig, ax, spec, n):
    """Whether a legend of n entries fits in the height it has (the axes, or the figure when outside): an
    automatic legend that does not fit is left out, as it would cover the plot or squeeze the axes."""
    lg = spec['legend']
    rows = math.ceil(n / max(1, int(lg['ncol'] or 1)))
    height = fig.get_size_inches()[1] * 72 * (1 if lg['loc'].startswith('outside') else ax.get_position().height)
    return rows * float(spec['text']['legend_size']) * 1.75 <= 0.9 * height


def _legend(fig, ax, spec, handles, labels, kind):
    lg = spec['legend']
    show = lg['show']
    if show == 'hide' or not handles or (show == 'auto' and len(handles) < 2 and kind != 'regression'):
        return
    if show == 'auto' and not _legend_fits(fig, ax, spec, len(handles)):
        return
    kw = dict(frameon=bool(lg['frame']), ncol=max(1, int(lg['ncol'] or 1)), title=lg['title'] or None,
              fontsize=float(spec['text']['legend_size']), title_fontsize=float(spec['text']['legend_size']))
    if lg['frame']:
        kw.update(fancybox=False, edgecolor='black', framealpha=1)
    loc = lg['loc']
    if lg.get('pos'):                      # dragged on the figure: its top left corner, in fractions of the axes
        leg = ax.legend(handles, labels, loc='upper left', bbox_to_anchor=lg['pos'], borderaxespad=0, **kw)
        _tag_legend(leg)
    elif loc.startswith('outside'):
        where = {'outside right': 'outside right upper', 'outside top': 'outside upper center',
                 'outside bottom': 'outside lower center'}.get(loc, 'outside right upper')
        if where != 'outside right upper' and lg['ncol'] in (1, '1', None):
            kw['ncol'] = min(len(handles), 4)
        _tag_legend(fig.legend(handles, labels, loc=where, **kw))
    else:
        _tag_legend(ax.legend(handles, labels, loc=loc, **kw))


OVERLAY_KINDS = {'line', 'scatter', 'step', 'area', 'errorbar', 'regression', 'stem', 'hist', 'kde', 'ecdf',
                 'hexbin', 'hist2d', 'contour', 'heatmap'}


def _draw_overlays(ax, spec, ser, df, overlay_data):
    """Analysis results drawn over the figure: a curve (or markers) and an optional error band.

    Each overlay is {'id', 'x', 'y', 'lo', 'hi', 'label', 'band_label', 'band', 'text', 'style': {...}}; its data comes
    from overlay_data[id] (a DataFrame) or, when it has no data of its own, from the plotted DataFrame.
    """
    for o in spec.get('overlays') or []:
        if not isinstance(o, dict) or o.get('hidden'):
            continue
        frame = (overlay_data or {}).get(o.get('id'))
        if frame is None:
            if o.get('dataset_id'):
                continue                        # its data is not available: skip rather than fail
            frame = df
        cols = [o.get('x'), o.get('y'), o.get('lo'), o.get('hi')]
        if not o.get('x') or not o.get('y') or any(c and c not in frame.columns for c in cols):
            continue
        st = o.get('style') or {}
        label = o.get('label') or o['y']
        color = st.get('color') or ser.used.get(str(st.get('color_of'))) \
            or ser.next(f'overlay:{o.get("id")}', label)['color']           # color_of: the colour of that series
        shown = st.get('legend', True) is not False          # style legend=False: drawn, but not in the legend
        ls = st.get('linestyle', '-')
        marker = st.get('marker') or None
        line = ls not in ('', 'none') or marker              # a band alone: no line to draw or list
        if color == 'text':                      # the colour of the figure's text (readable on any style)
            color = matplotlib.rcParams['text.color']
        if ser.log is not None and o.get('id') is not None:
            ser.log.add_overlay(o.get('id'), label, color)
        sub = frame[[c for c in dict.fromkeys(cols) if c]].apply(pd.to_numeric, errors='coerce')
        sub = sub.dropna(subset=[o['x'], o['y']]).sort_values(o['x'], kind='stable')
        text = o.get('text') if o.get('text') in frame.columns else None
        x = sub[o['x']].to_numpy(float)
        if o.get('lo') and o.get('hi') and o.get('band', True):
            band = sub[[o['lo'], o['hi']]].notna().all(axis=1).to_numpy()
            ax.fill_between(x[band], sub[o['lo']].to_numpy(float)[band], sub[o['hi']].to_numpy(float)[band],
                            color=color, alpha=float(st.get('band_alpha', 0.22)), linewidth=0,
                            step=st.get('band_step') or None,      # 'post' for step curves (Kaplan–Meier)
                            label=f'{label} ({o.get("band_label") or "95% CI"})' if shown else '_nolegend_', zorder=1.5)
        if line:
            ax.plot(x, sub[o['y']].to_numpy(float), color=color, ls='none' if ls in ('', 'none') else ls,
                    lw=float(st.get('linewidth') or spec['style']['linewidth']), marker=marker,
                    ms=float(st.get('markersize') or spec['style']['markersize'] * 1.4),
                    label=label if shown else '_nolegend_', zorder=3)
        if o.get('note') and o.get('note_shown', True) is not False:
            _draw_note(ax, spec, str(o['note']), color, f'note:{o.get("id")}', x, sub[o['y']].to_numpy(float))
        if text:                                  # value labels above each point (below for minima)
            below = st['text_below'] if 'text_below' in st else marker == '^'   # older layers: from the marker
            labels = ax.__dict__.setdefault('_pp_labels', [])        # placed by _place_labels once drawn
            ms = float(st.get('markersize') or spec['style']['markersize'] * 1.4) if marker else 0.0
            rank = o.get('text_rank') if o.get('text_rank') in frame.columns else None
            ranks = pd.to_numeric(frame.loc[sub.index, rank], errors='coerce').to_numpy(float) if rank \
                else np.zeros(len(sub))
            group = {'max': int(o['text_max']) if _num(o.get('text_max')) else None}    # shared by the layer's labels
            for xv, yv, tv, rv in zip(x, sub[o['y']].to_numpy(float), frame.loc[sub.index, text], ranks):
                if pd.isna(tv) or not str(tv).strip():
                    continue                          # an empty label: nothing to write for this point
                labels.append({'id': f'label:{o.get("id")}:{xv:.6g}', 'xy': (xv, yv), 'text': str(tv),
                               'below': bool(below), 'marker': ms, 'rank': rv if np.isfinite(rv) else -np.inf,
                               'group': group, 'vertical': o.get('text_vertical') if o.get('text_vertical') == 'auto'
                               else bool(o.get('text_vertical'))})


def _draw_overlays3d(ax, spec, ser, df, overlay_data):
    """Analysis layers on 3D axes: only those with heights (z), each a line at (x, y, z) — the path of a profile
    over the surface. It is kept in front of the surface (mplot3d would sort it behind the faces it lies on), with
    a light edge so it reads on any colour map; the rotatable preview draws it the same way (view3d, 'front')."""
    from matplotlib import patheffects
    drawn = False
    for o in spec.get('overlays') or []:
        if not isinstance(o, dict) or o.get('hidden') or not o.get('z'):
            continue
        frame = (overlay_data or {}).get(o.get('id'))
        if frame is None:
            if o.get('dataset_id'):
                continue
            frame = df
        cols = [o.get('x'), o.get('y'), o['z']]
        if not all(cols) or any(c not in frame.columns for c in cols):
            continue
        sub = frame[list(dict.fromkeys(cols))].apply(pd.to_numeric, errors='coerce').dropna()
        if sub.empty:
            continue
        st = o.get('style') or {}
        label = o.get('label') or o['y']
        color = st.get('color') or ser.used.get(str(st.get('color_of'))) or ser.next(f'overlay:{o.get("id")}', label)['color']
        if color == 'text':
            color = matplotlib.rcParams['text.color']
        if ser.log is not None and o.get('id') is not None:
            ser.log.add_overlay(o.get('id'), label, color)
        lw = float(st.get('linewidth') or spec['style']['linewidth']) * 1.4
        line, = ax.plot(sub[o['x']].to_numpy(float), sub[o['y']].to_numpy(float), sub[o['z']].to_numpy(float),
                        color=color, lw=lw, ls=st.get('linestyle') or '-', zorder=10, axlim_clip=True,
                        label=label if st.get('legend', True) is not False else '_nolegend_',
                        path_effects=[patheffects.Stroke(linewidth=lw + 2, foreground='white', alpha=0.85),
                                      patheffects.Normal()])
        line._pp_front = True                       # web/view3d.js draws it after the surface, with the same edge
        drawn = True
    if drawn:
        ax.computed_zorder = False                  # the order of zorder: the surface first, then the layers


def _draw_note(ax, spec, note, color, key, x=None, y=None):
    """A box of values (e.g. a fit's parameters) at the top of the axes, above its curve (the point where the curve
    stands farthest from its median, i.e. its peak), in the curve's colour; top left without a curve. Boxes of curves
    close to each other stack downwards. Each one can be dragged and rewritten like any text (key in spec)."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.transforms import ScaledTranslation
    fig = _root_figure(ax)                           # the whole figure, also for a panel of a layout
    size = FontProperties(size=matplotlib.rcParams['legend.fontsize']).get_size_in_points()
    frac, xd = 0.02, None
    if x is not None and y is not None and len(x):
        xd = float(x[int(np.nanargmax(np.abs(y - np.nanmedian(y))))])
        lo, hi = ax.dataLim.x0, ax.dataLim.x1
        if np.isfinite([lo, hi]).all() and hi > lo:
            frac = float(np.clip((xd - lo) / (hi - lo), 0, 1))
    notes = ax.__dict__.setdefault('_pp_notes', [])          # (place along x, height in points) of the boxes above
    below = sum(h for f, h in notes if abs(f - frac) < 0.35)
    ha = 'left' if frac < 0.3 else 'right' if frac > 0.7 else 'center'
    base = ax.transAxes if xd is None else ax.get_xaxis_transform()
    artist = ax.text(0.02 if xd is None else xd, 0.98, note,
                     transform=base + ScaledTranslation(0, -below / 72, fig.dpi_scale_trans),
                     ha='left' if xd is None else ha, va='top', fontsize=size, color=color, zorder=6, linespacing=1.3,
                     bbox={'boxstyle': 'round,pad=0.35', 'facecolor': ax.get_facecolor(), 'edgecolor': color,
                           'alpha': 0.88, 'linewidth': 0.8})
    _move_text(fig, artist, key, spec)
    lines = artist.get_text().count('\n') + 1
    notes.append((frac, lines * size * 1.3 + size * 1.4))
    ax.__dict__.setdefault('_pp_note_artists', []).append(artist)


def _note_room(fig, ax, spec):
    """Raise the top of the y axis so the boxes of values sit above the data instead of covering the peaks
    (not when the user fixed y max, never by more than LABEL_ROOM), and keep an automatic legend off them."""
    from matplotlib.patches import Rectangle
    boxes = ax.__dict__.pop('_pp_note_artists', [])
    if not boxes:
        return
    a = spec['axes']
    renderer = fig._get_renderer()
    free = [bx for bx in boxes if bx._pp_id not in spec['moved']]
    if free and ax.get_yscale() == 'linear' and not a['invert_y'] and _num(a['ymax']) is None:
        fig.draw_without_rendering()
        bottom = min(bx.get_window_extent(renderer).y0 for bx in free) - 4 * fig.dpi / 72
        b, t = ax.get_ylim()
        top, y0, H = ax.dataLim.y1, ax.bbox.y0, ax.bbox.height
        room = bottom - y0
        if np.isfinite([b, t, top]).all() and t > b and room > H / LABEL_ROOM:
            need = b + (top - b) * H / room
            if need > t:
                ax.set_ylim(b, min(need, b + (t - b) * LABEL_ROOM))
    # Legend at 'best': Matplotlib avoids lines and patches only, so each box gets an invisible stand-in.
    legend = ax.get_legend()
    if legend is not None and legend._loc == 0:
        fig.draw_without_rendering()
        inv = ax.transData.inverted()
        xlim, ylim = ax.get_xlim(), ax.get_ylim()
        ax.set_xlim(xlim)                 # the stand-ins must not change the limits
        ax.set_ylim(ylim)
        for bx in boxes:
            bb = bx.get_window_extent(renderer)
            (x0, y0_), (x1, y1) = inv.transform([[bb.x0, bb.y0], [bb.x1, bb.y1]])
            ax.add_patch(Rectangle((x0, y0_), x1 - x0, y1 - y0_, facecolor='none', edgecolor='none', linewidth=0,
                                   label='_nolegend_', zorder=0))


# ------------------------------------------------------------------ value labels without overlaps
# All distances in points, so the preview and an export at any DPI place the labels alike.
LABEL_GAP = 2.5          # between a label and its marker
LABEL_PAD = 1.2          # free space kept around each label
LABEL_ROOM = 2.5         # the axes grow at most this many times to make room above the points
LABEL_REACH = 40.0       # a label moved off its point stays this close to it; farther, it is left out


def _curve_samples(P, step):
    """Points along a polyline (display coordinates, NaN = break) at most `step` apart."""
    P = np.asarray(P, dtype=float)
    ok = np.isfinite(P).all(axis=1)
    if ok.sum() < 2:
        return P[ok]
    seg = ok[:-1] & ok[1:]
    a, b = P[:-1][seg], P[1:][seg]
    n = np.clip(np.ceil(np.hypot(*(b - a).T) / step).astype(int), 1, 400)
    idx = np.repeat(np.arange(a.shape[0]), n)
    frac = (np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)) / np.repeat(n, n)
    return np.vstack([a[idx] + (b - a)[idx] * frac[:, None], P[ok][-1:]])


def _obstacles(ax, pt):
    """What a label should not cover: the curves (as close samples) and the markers ([x, y, radius]), in pixels."""
    view = ax.bbox
    curves, marks = [], []
    for line in ax.get_lines():
        if not line.get_visible() or not len(line.get_xydata()):
            continue
        P = line.get_transform().transform(line.get_xydata())
        if line.get_linestyle() not in ('None', 'none', '', ' '):
            curves.append(_curve_samples(P, 1.2 * pt))
        if line.get_marker() not in (None, 'None', 'none', '', ' '):
            marks.append(np.column_stack([P, np.full(len(P), line.get_markersize() / 2 * pt)]))
    for col in ax.collections:                    # scatter points
        offs = col.get_offsets()
        if col.get_visible() and len(offs) and len(offs) < 200_000 and hasattr(col, 'get_sizes') and len(col.get_sizes()):
            P = col.get_offset_transform().transform(offs)
            marks.append(np.column_stack([P, np.full(len(P), np.sqrt(col.get_sizes()[0]) / 2 * pt)]))
    curves = np.vstack(curves) if curves else np.empty((0, 2))
    marks = np.vstack(marks) if marks else np.empty((0, 3))
    inside = lambda A: A[(A[:, 0] >= view.x0 - 50) & (A[:, 0] <= view.x1 + 50) & (A[:, 1] >= view.y0 - 50)  # noqa: E731
                         & (A[:, 1] <= view.y1 + 50) & np.isfinite(A[:, :2]).all(axis=1)]
    return inside(curves), inside(marks)


def _make_room(fig, ax, spec, items, sizes, pt):
    """Stretch the y axis (above the points, or below them for minima) so each label fits over its point
    inside the axes; not when the user fixed that limit, and never by more than LABEL_ROOM."""
    a = spec['axes']
    if ax.get_yscale() not in ('linear', 'log'):
        return False
    H = ax.bbox.height
    b, t = ax.get_ylim()                          # values at the bottom and at the top of the axes
    tr = ax.yaxis.get_transform()
    sb, st = tr.transform(np.array([[b], [t]], dtype=float)).ravel()
    grown = False
    for below in (False, True):
        fixed = a['ymin'] if (below != bool(a['invert_y'])) else a['ymax']
        if _num(fixed) is not None:
            continue
        need = 1.0
        for it, (w, h) in zip(items, sizes):
            if it['below'] != below or it.get('fixed'):
                continue
            f = ax.transAxes.inverted().transform(ax.transData.transform(it['xy']))[1]
            if not np.isfinite(f) or not 0 <= f <= 1:
                continue
            f = 1 - f if below else f             # distance from the edge the label grows from
            o = (it['marker'] / 2 + LABEL_GAP + 3 * LABEL_PAD) * pt + h     # clear of the frame
            if H - o > 0.3 * H:
                need = max(need, f * H / (H - o))
        if need > 1.0:
            need = min(need, LABEL_ROOM)
            if below:
                sb = st - (st - sb) * need
            else:
                st = sb + (st - sb) * need
            grown = True
    if grown:
        lo, hi = tr.inverted().transform(np.array([[sb], [st]])).ravel()
        if np.isfinite(lo) and np.isfinite(hi) and lo != hi:
            ax.set_ylim(lo, hi)
            return True
    return False


def _place_labels(fig, ax, spec):
    """Value labels of the overlays (peak positions…): each over its point (under it for minima). A label that
    would cover another one, a curve or the legend moves up or aside, at most LABEL_REACH away, and is joined to
    its point by a thin leader line; with no free place there (or only across another leader) it is left out, so
    a crowded figure shows fewer labels instead of a tangle of lines. A layer with a budget (text_max) labels only
    that many of its points in view, the highest ranked first; its labels are written upwards when text_vertical is
    True, or when it is 'auto' and that leaves out fewer of them. Labels the user dragged (spec['moved']) stay
    where they were put."""
    from matplotlib.text import Text
    items = ax.__dict__.pop('_pp_labels', None)
    if not items:
        return
    size = float(spec['text']['tick_size']) * 0.9
    color = matplotlib.rcParams['text.color']
    pt = fig.dpi / 72
    renderer = fig._get_renderer()

    def measure(text, upright):
        tb = Text(0, 0, text, fontsize=size, figure=fig, rotation=90 if upright else 0).get_window_extent(renderer)
        return tb.width, tb.height
    for it in items:
        it['text'] = spec['texts'].get(it['id'], it['text'])
        it['_auto'] = it.get('vertical') == 'auto'           # upright only if that labels more points
        it['vertical'] = it.get('vertical') is True
        it['_sizes'] = {False: measure(it['text'], False)}
        if it['vertical'] or it['_auto']:
            it['_sizes'][True] = measure(it['text'], True)
        if it['id'] in spec['moved']:
            it['fixed'] = spec['moved'][it['id']]
    sizes = lambda: [it['_sizes'][it['vertical']] for it in items]     # noqa: E731
    fig.draw_without_rendering()                  # the final layout and limits
    if _make_room(fig, ax, spec, items, sizes(), pt):
        fig.draw_without_rendering()
    legend = ax.get_legend()
    if legend is not None and legend.get_visible() and legend._loc == 0:   # 'best': keep the place it chose
        bb = legend.get_window_extent(renderer)
        legend.set_loc(tuple(ax.transAxes.inverted().transform((bb.x0, bb.y0))))
    view = ax.bbox
    pad = LABEL_PAD * pt
    keep_out, curves, marks = [], np.empty((0, 2)), np.empty((0, 3))
    placed = []                                   # [x0, y0, x1, y1] of the labels already placed

    def rect(it, w, h, dx, dy):                   # dx, dy in pixels from the point to the label's near edge
        X, Y = it['_d']
        x0 = X + dx - w / 2
        return (x0, Y - dy - h, x0 + w, Y - dy) if it['below'] else (x0, Y + dy, x0 + w, Y + dy + h)

    def hits(r, P, g=0.0):                        # points of P (grown by g, e.g. marker radii) in r
        if not len(P):
            return 0
        return int(np.count_nonzero((P[:, 0] + g >= r[0] - pad) & (P[:, 0] - g <= r[2] + pad)
                                    & (P[:, 1] + g >= r[1] - pad) & (P[:, 1] - g <= r[3] + pad)))

    def overlaps(r, others):
        return any(r[0] < o[2] + pad and r[2] > o[0] - pad and r[1] < o[3] + pad and r[3] > o[1] - pad for o in others)

    leaders = []                                  # leader lines already drawn: ((x0, y0), (x1, y1))

    def leader_of(it, r):                         # from the point to the middle of the label's near edge
        return (tuple(it['_d']), ((r[0] + r[2]) / 2, r[3] if it['below'] else r[1]))

    def crossings(seg):
        (ax_, ay_), (bx_, by_) = seg
        n = 0
        for (cx_, cy_), (dx_, dy_) in leaders:
            d1 = (bx_ - ax_) * (cy_ - ay_) - (by_ - ay_) * (cx_ - ax_)
            d2 = (bx_ - ax_) * (dy_ - ay_) - (by_ - ay_) * (dx_ - ax_)
            d3 = (dx_ - cx_) * (ay_ - cy_) - (dy_ - cy_) * (ax_ - cx_)
            d4 = (dx_ - cx_) * (by_ - cy_) - (dy_ - cy_) * (bx_ - cx_)
            n += d1 * d2 < 0 and d3 * d4 < 0
        s = np.linspace(0.15, 0.95, 6)[:, None]
        P = np.array(seg[0]) + (np.array(seg[1]) - np.array(seg[0])) * s
        return n + sum(hits(o, P) > 0 for o in placed)

    def survey():                                 # where the points, curves and legend are, for the axes as they are
        nonlocal keep_out, curves, marks
        keep_out = [legend.get_window_extent(renderer)] if legend is not None and legend.get_visible() else []
        curves, marks = _obstacles(ax, pt)
        for it in items:
            it['_d'] = ax.transData.transform(it['xy'])
            it['_in'] = bool(np.isfinite(it['_d']).all() and view.x0 - 1 <= it['_d'][0] <= view.x1 + 1
                             and view.y0 - 1 <= it['_d'][1] <= view.y1 + 1)
            it['_base'] = (it['marker'] / 2 + LABEL_GAP) * pt
            it['_out'] = False
        budgets = {}                              # layers with at most so many labels in view: the best ranked
        for it in items:
            if it['_in'] and (it.get('group') or {}).get('max') is not None:
                budgets.setdefault(id(it['group']), []).append(it)
        for members in budgets.values():
            free = sorted((it for it in members if not it.get('fixed')), key=lambda it: -it['rank'])
            for it in free[max(members[0]['group']['max'] - (len(members) - len(free)), 0):]:
                it['_out'] = True

    def place():
        """Place every label (the dragged ones first); returns how many are written."""
        placed.clear()
        leaders.clear()
        for it in items:
            it.pop('fixed_px', None)
            it['_skip'] = False
            it['_wh'] = it['_sizes'][it['vertical']]
            if it.get('fixed') and it['_in']:
                dx, dy = (c * pt for c in it['fixed'])
                placed.append(rect(it, *it['_wh'], dx, -dy if it['below'] else dy))
                leaders.append(leader_of(it, placed[-1]))
        order = sorted((it for it in items if it['_in'] and not it.get('fixed') and not it['_out']),
                       key=lambda it: it['_d'][1] if it['below'] else -it['_d'][1])     # the most prominent first
        for it in order:                          # where each label would go by itself: kept free for it
            it['_own'] = rect(it, *it['_wh'], 0, it['_base'])
        for n, it in enumerate(order):
            place_one(it, [o['_own'] for o in order[n + 1:]])
        return sum(not it['_skip'] for it in order)

    def place_one(it, others):
        w, h = it['_wh']
        X, Y = it['_d']
        near = (np.abs(curves[:, 0] - X) < 4 * w + 2 * pad) if len(curves) else None
        C = curves[near] if near is not None else curves
        M = marks[np.abs(marks[:, 0] - X) < 4 * w + 2 * pad] if len(marks) else marks
        best = None
        reach = LABEL_REACH * pt
        for k in range(14):
            dy = it['_base'] + k * (h + pad)
            if k and dy - it['_base'] > reach:
                break
            for j, dx in enumerate((0, 0.6, -0.6, 1.2, -1.2, 1.8, -1.8, 2.6, -2.6, 3.4, -3.4)):
                if abs(dx * w) > reach:
                    continue
                r = rect(it, w, h, dx * w, dy)
                outside = r[0] < view.x0 + 1 or r[2] > view.x1 - 1 or r[1] < view.y0 + 1 or r[3] > view.y1 - 1
                cost = (1e6 if overlaps(r, placed) else 0) + (1e4 if outside else 0) + 60 * overlaps(r, others) \
                    + 1e4 * sum(overlaps(r, [(b.x0, b.y0, b.x1, b.y1)]) for b in keep_out) \
                    + 6 * hits(r, C) + 25 * hits(r, M[:, :2], M[:, 2] if len(M) else 0) \
                    + 1.5 * k + 0.9 * abs(dx) + (2 + 1e4 * crossings(leader_of(it, r)) if (k or dx) else 0)
                if best is None or cost < best[0]:
                    best = (cost, dx * w, dy, r)
            if best[0] < 1.5 * (k + 1) + 3:       # clean spot: higher rows can only cost more
                break
        if best[0] >= 1e4:                        # on another label or the legend, outside the axes, across a leader
            it['_skip'] = True
            return
        it['fixed_px'] = best[1:3]
        placed.append(best[3])
        if best[1] or best[2] > it['_base']:
            leaders.append(leader_of(it, best[3]))

    survey()
    shown = place()
    auto = [it for it in items if it['_auto']]
    if any(it['_skip'] for it in auto):
        # Labels were left out: written upwards (with more room above the points if needed) more of them may fit.
        ylim = ax.get_ylim()
        for it in auto:
            it['vertical'] = True
        grown = _make_room(fig, ax, spec, items, sizes(), pt)
        if grown:
            fig.draw_without_rendering()
            survey()
        if place() <= shown:                      # no more labels upright: back to horizontal
            for it in auto:
                it['vertical'] = False
            if grown:
                ax.set_ylim(ylim)
                fig.draw_without_rendering()
                survey()
            place()

    for it in items:
        if it['_skip'] or it['_out']:
            continue
        if 'fixed_px' in it:
            dx, dy = it['fixed_px'][0] / pt, it['fixed_px'][1] / pt
            dy = -dy if it['below'] else dy
        elif it.get('fixed'):
            dx, dy = it['fixed']
        else:
            dx, dy = 0.0, -(it['_base'] / pt) if it['below'] else it['_base'] / pt
        base = it['_base'] / pt
        leader = abs(dx) > 0.5 or abs(dy) > base + 0.5
        kw = {}
        if leader:
            kw['arrowprops'] = {'arrowstyle': '-', 'color': color, 'lw': 0.5, 'alpha': 0.8,
                                'shrinkA': 0.5, 'shrinkB': it['marker'] / 2 + 0.8}
        ann = ax.annotate(it['text'], it['xy'], xytext=(dx, dy), textcoords='offset points', ha='center',
                          va='top' if it['below'] else 'bottom', zorder=4, color=color, fontsize=size,
                          rotation=90 if it.get('vertical') else 0, **kw)
        ann._pp_id, ann._pp_offset, ann._pp_label = it['id'], (round(dx, 2), round(dy, 2)), True


def _tag_texts(fig, ax, spec, pid='', ax2=None, cbar=None):
    """Name the titles and axis labels the user can drag and rewrite, and move those already dragged
    (spec['moved']). field: where the text is kept in the specification (None: in spec['texts'])."""
    single = not pid                                    # one set of axes: its labels are the figure's own
    texts = [('title', ax.title if ax.title.get_text() else ax._left_title, 'text.title' if single else None),
             ('xlabel', ax.xaxis.label, 'text.xlabel'), ('ylabel', ax.yaxis.label, 'text.ylabel')]
    if ax.name == '3d':
        texts.append(('zlabel', ax.zaxis.label, 'text.zlabel'))
    if ax2 is not None:
        texts.append(('y2label', ax2.yaxis.label, 'text.y2label'))
    if cbar is not None:
        texts.append(('cblabel', cbar.ax.yaxis.label if cbar.orientation == 'vertical' else cbar.ax.xaxis.label,
                      'text.zlabel'))
    for name, artist, field in texts:
        _move_text(fig, artist, pid + name, spec, field)


def _move_text(fig, artist, key, spec, field=None):
    """Make a text draggable under the name key: rewritten (spec['texts'], when it has no field of its
    own) and moved by the offset in points the user dragged it (spec['moved'])."""
    from matplotlib.transforms import ScaledTranslation
    if artist is None:
        return
    if field is None and key in spec['texts']:
        artist.set_text(spec['texts'][key])
    if not artist.get_text():
        return
    dx, dy = spec['moved'].get(key, (0.0, 0.0))
    if dx or dy:
        artist.set_transform(artist.get_transform() + ScaledTranslation(dx / 72, dy / 72, fig.dpi_scale_trans))
    artist._pp_id, artist._pp_offset, artist._pp_field = key, (dx, dy), field


NO_REF_KINDS = {'pie', 'polar', 'corr', 'pairplot'}


def _ref_value(v):
    """A position on an axis: a number, or a date ('2024-05-01') on a date axis; None if neither."""
    if isinstance(v, bool) or v is None or v == '':
        return None
    if isinstance(v, (int, float, np.integer, np.floating)):
        return float(v) if np.isfinite(v) else None
    try:
        return float(str(v).replace(',', '.')) if re.fullmatch(r'\s*[-+]?[\d.,]+(e[-+]?\d+)?\s*', str(v), re.I) else \
            float(mdates.date2num(pd.Timestamp(str(v))))
    except (ValueError, TypeError, OverflowError):
        return None


def _draw_refs(fig, ax, spec, pid=''):
    """Reference lines (axvline / axhline) and bands (axvspan / axhspan) with their labels at the edge of the
    axes; a label can be dragged and rewritten like any text (key 'ref:<id>')."""
    from matplotlib.font_manager import FontProperties
    size = FontProperties(size=matplotlib.rcParams['legend.fontsize']).get_size_in_points()
    lw = float(spec['style']['linewidth']) * 0.8
    for r in spec['refs']:
        if r.get('hidden'):
            continue
        a, b = _ref_value(r.get('value')), _ref_value(r.get('to'))
        color = r['color'] if re.fullmatch(r'#[0-9a-fA-F]{6}', str(r.get('color') or '')) else None
        vertical = r['axis'] == 'x'
        if b is not None and b != a:
            lo, hi = sorted((a, b))
            (ax.axvspan if vertical else ax.axhspan)(lo, hi, color=color or '#8a8a8a', alpha=0.18, linewidth=0,
                                                       zorder=0.5, label='_nolegend_')
            at = (lo + hi) / 2
        else:
            ls = r.get('linestyle') if r.get('linestyle') in ('-', '--', ':', '-.') else '--'
            (ax.axvline if vertical else ax.axhline)(a, color=color or '#555555', ls=ls, lw=lw, zorder=2.5,
                                                     label='_nolegend_')
            at = a
        if r.get('label'):
            if vertical:
                t = ax.text(at, 0.98, str(r['label']), transform=ax.get_xaxis_transform(), rotation=90,
                            ha='right' if b is None else 'center', va='top', fontsize=size, color=color or '#333333',
                            zorder=6)
            else:
                t = ax.text(0.99, at, str(r['label']), transform=ax.get_yaxis_transform(), ha='right',
                            va='bottom' if b is None else 'center', fontsize=size, color=color or '#333333', zorder=6)
            _move_text(fig, t, f'{pid}ref:{r.get("id")}', spec)


MASKABLE_KINDS = {'line', 'scatter', 'step', 'errorbar', 'stem', 'regression', 'area'}


def _draw_masked(ax, d, masked, ycols, spec):
    """The rows the user excluded, as grey crosses at their place (one legend entry for all)."""
    x = d.spec['x']
    label = 'esclusi' if spec.get('lang') == 'it' else 'excluded'
    for k, y in enumerate(c for c in ycols if c in masked.columns):
        xv = (pd.to_numeric(masked[x], errors='coerce') if x and x in masked.columns
              else pd.Series(masked.index, index=masked.index, dtype=float))
        yv = pd.to_numeric(masked[y], errors='coerce')
        ax.scatter(xv, yv, marker='x', s=float(spec['style']['markersize']) ** 2 * 1.6, color='0.55', linewidths=1.2,
                   zorder=4, label=label if k == 0 else '_nolegend_')


EXTRA_KINDS = {'line', 'scatter', 'step', 'errorbar', 'stem', 'regression', 'area', 'hist', 'kde', 'ecdf', 'polar'}


def _file_data(frame, spec, extra, name):
    """Data view of another loaded file, with its own X / Y / error columns."""
    sub = dict(spec, x=extra.get('x') or None, y=[c for c in (extra.get('y') or []) if c],
               xerr=None, yerr=extra.get('yerr') or None, hue=None, z=None, y2=[])
    d = Data(frame, sub)
    d.label_prefix = name
    d.key_prefix = f'{extra.get("id")}:'
    return d


def _layers(df, spec, extra_data):
    """[(name, Data)] for the figure: the main file plus each enabled extra file that has data.

    Each Data gets .pos, the file's place in the page's list of loaded files (spec['main_pos'], extra['pos']):
    files are drawn in that order, so colours, legend and panels stay the same whichever file is the main one
    (the one analysed). Without positions the main file comes first, then the others as listed.
    """
    main = Data(df, spec)
    main.pos = spec.get('main_pos') or 0
    extras = [e for e in spec.get('extra') or [] if isinstance(e, dict) and e.get('enabled', True)]
    layers = [(spec.get('name') or '', main)]
    for k, e in enumerate(extras):
        frame = (extra_data or {}).get(e.get('id'))
        if frame is None or not (e.get('y') or spec['kind'] in ('hist', 'kde', 'ecdf')):
            continue
        try:
            d = _file_data(frame, spec, e, e.get('name') or '')
        except SpecError:
            continue
        pos = _num(e.get('pos'))
        d.pos = pos if pos is not None else main.pos + k + 1
        layers.append((e.get('name') or e.get('id'), d))
    if len(layers) > 1 and spec.get('name'):
        main.label_prefix = spec['name']
    return layers


def _series_count(df, spec, layers):
    """How many coloured series the figure will have (to spread a colour-map palette over them)."""
    if spec['kind'] == 'pie':                   # one colour per slice
        try:
            return max(1, len(_aggregate(Data(df, spec), spec['y'][:1])[0]))
        except (SpecError, KeyError, ValueError, TypeError):
            return 12
    groups = 1
    if spec['hue'] and spec['hue'] in df.columns:
        groups = df[spec['hue']].nunique()
    elif spec['kind'] in ('box', 'violin', 'strip', 'swarm') and spec['x'] in df.columns and len(spec['y']) == 1:
        groups = df[spec['x']].nunique()
    n = (len(spec['y']) + len(spec['y2'] or [])) * max(1, groups)
    n += sum(len(d.spec['y']) for _, d in layers[1:])
    n += sum(1 for o in spec.get('overlays') or [] if isinstance(o, dict) and not (o.get('style') or {}).get('color'))
    return max(1, int(n))


def _projection(kind):
    return 'polar' if kind == 'polar' else '3d' if kind in catalog.THREE_D_KINDS else None


def build_figure(df, spec, overlay_data=None, extra_data=None, series_log=None, masked=None, target=None, panels=None):
    """Create the Matplotlib Figure. Call inside style_context(spec) and rc_context(_rc(spec)).

    extra_data: {extra id: DataFrame} for spec['extra'] (other files drawn in the same figure).
    masked: rows of df the user excluded (already left out of df): drawn as grey crosses, out of the curves.
    series_log: a ColorLog that records the colour given to each series and layer.
    """
    spec = normalize_spec(spec)
    if panels:
        return _composite(spec, panels)
    kind = spec['kind']
    w, h = figure_size(spec)
    bg = spec['figure'].get('background') or None
    # target: a subfigure of a layout of several figures (_composite), drawn like a figure of its own.
    fig = target if target is not None else Figure(figsize=(w, h), layout='constrained',
                                                   facecolor=bg if spec['style']['base'] != 'dark' else None)
    weight = 'bold' if spec['text']['bold_labels'] else 'normal'

    if kind == 'pairplot':
        return _pairplot(fig, Data(df, spec), Series(spec, series_log, _series_count(df, spec, [None])), spec, weight)

    df, extra_data, masked = figure_data(df, spec, extra_data, masked)
    layers = _layers(df, spec, extra_data)
    if kind not in WHOLE_TABLE_KINDS:
        drawn = len(spec['y']) + len(spec['y2'] or []) + sum(len(d.spec['y']) for _, d in layers[1:])
        if drawn > MAX_DRAWN_SERIES:
            raise SpecError(f'{drawn:,} series are too many to draw one by one (at most {MAX_DRAWN_SERIES:,}): '
                            f'draw a heat map, or choose a block of columns.',
                            'too_many_series', n=drawn, max=MAX_DRAWN_SERIES)
    n_series = _series_count(df, spec, layers)
    layout = spec.get('layout') or {}
    if layout.get('mode') == 'panels' and len(layers) > 1:
        main = layers[0][1]
        layers = sorted(layers, key=lambda layer: layer[1].pos)
        n = len(layers)
        ncols = max(1, min(n, int(layout.get('ncols') or 2)))
        nrows = -(-n // ncols)
        share = bool(layout.get('share', True))
        axes = fig.subplots(nrows, ncols, squeeze=False, sharex=share and kind not in catalog.THREE_D_KINDS,
                            sharey=share and kind not in catalog.THREE_D_KINDS,
                            subplot_kw={'projection': _projection(kind)} if _projection(kind) else None)
        for i, ax in enumerate(axes.flat):
            if i >= n:
                ax.set_visible(False)
                continue
            name, d = layers[i]
            d.label_prefix = ''
            letter = f'({chr(97 + i)})' if layout.get('letters', True) else ''
            title = ' '.join(t for t in (letter, name if layout.get('titles', True) else '') if t)
            _draw_panel(fig, ax, d, Series(spec, series_log, n_series), spec, kind, [], overlay_data, title=title, overlays=d is main,
                        outer_x=i // ncols == nrows - 1 or i + ncols >= n, outer_y=i % ncols == 0 or not share,
                        pid=f'p{i}.')
        if spec['text']['title']:
            _move_text(fig, fig.suptitle(spec['text']['title'], fontweight=weight), 'suptitle', spec, 'text.title')
        return fig

    ax = fig.add_subplot(projection=_projection(kind))
    extras = [d for _, d in layers[1:]] if kind in EXTRA_KINDS else []
    _draw_panel(fig, ax, layers[0][1], Series(spec, series_log, n_series), spec, kind, extras, overlay_data,
                title=spec['text']['title'], masked=masked)
    if spec['inset'].get('show') and kind in INSET_KINDS:
        _draw_inset(fig, ax, layers[0][1], extras, spec, kind, overlay_data, n_series)
    return fig


MAX_PANELS = 12


class _Cell:
    """A subfigure of a layout seen as a figure by the drawing code: axes, texts and legends go to the subfigure;
    its size is the cell's; renderer, canvas and drawing are the whole figure's."""

    def __init__(self, sub):
        self._sub = sub

    def __getattr__(self, name):
        try:
            return getattr(self._sub, name)
        except AttributeError:
            return getattr(self._sub.figure, name)

    def get_size_inches(self):
        root = self._sub.figure
        bb = self._sub.bbox
        return np.array([bb.width / root.dpi, bb.height / root.dpi])


def grid_places(spans, ncols):
    """Where each panel goes in a grid of ncols columns: [(row, col, rows, cols)], given [(cols, rows)] it spans.
    Filled row by row in the order of the panels (as CSS grid does): a panel goes in the first free place after the
    previous one where it fits, so the letters keep their reading order; a wide one starts a new row if it must."""
    taken, out, cursor = set(), [], 0
    for cs, rs in spans:
        cs, rs = max(1, min(ncols, int(cs or 1))), max(1, min(MAX_PANELS, int(rs or 1)))
        k = cursor
        while True:
            r, c = divmod(k, ncols)
            if c + cs <= ncols and not any((r + i, c + j) in taken for i in range(rs) for j in range(cs)):
                break
            k += 1
        taken |= {(r + i, c + j) for i in range(rs) for j in range(cs)}
        out.append((r, c, rs, cs))
        cursor = k + cs
    return out


def _composite(spec, panels):
    """Several figures in one: each panel (a figure of its own — data, kind, style of series, analysis layers,
    insets…) drawn in a cell of a grid of subfigures, with a letter (a), (b)… that can be dragged and rewritten.
    spec gives the size, the fonts, the number of columns (layout.ncols), the cells each panel spans
    (layout.spans: [[cols, rows], …] in the order of the panels), the letters (layout.letters) and the title.
    panels: [{'df', 'spec', 'overlay_data', 'extra_data', 'masked'}]."""
    panels = panels[:MAX_PANELS]
    n = len(panels)
    lay = spec.get('layout') or {}
    spans = [s if isinstance(s, (list, tuple)) and len(s) == 2 else (1, 1) for s in (lay.get('spans') or [])]
    spans = [(_num(c) or 1, _num(r) or 1) for c, r in spans[:n]] + [(1, 1)] * (n - len(spans[:n]))
    ncols = max(1, min(max(n, max(int(c) for c, _ in spans)), int(_num(lay.get('ncols')) or 2)))
    places = grid_places(spans, ncols)
    nrows = max(r + rs for r, _, rs, _ in places)
    w, h = figure_size(spec)
    bg = spec['figure'].get('background') or None
    fig = Figure(figsize=(w, h), layout='constrained', facecolor=bg if spec['style']['base'] != 'dark' else None)
    grid = fig.add_gridspec(nrows, ncols, wspace=0.02, hspace=0.02)
    weight = 'bold' if spec['text']['bold_labels'] else 'normal'
    for i, (r, c, rs, cs) in enumerate(places):
        cell = fig.add_subfigure(grid[r:r + rs, c:c + cs])
        p = panels[i]
        pspec = {**(p.get('spec') or {}), 'compose': None}
        build_figure(p['df'], pspec, p.get('overlay_data'), p.get('extra_data'), None, masked=p.get('masked'),
                     target=_Cell(cell))
        if lay.get('letters', True):         # a title of the cell: the layout leaves room for it above the axes
            letter = cell.suptitle(f'({chr(97 + i)})', x=0.01, ha='left', fontweight='bold',
                                   fontsize=spec['text']['title_size'])
            _move_text(fig, letter, f'panel:{i}', spec)
    if spec['text']['title']:
        _move_text(fig, fig.suptitle(spec['text']['title'], fontweight=weight), 'suptitle', spec, 'text.title')
    return fig


INSET_KINDS = {'line', 'scatter', 'step', 'errorbar', 'area', 'stem', 'regression', 'hist'}
INSET_PLACES = {'upper right': (1, 1), 'upper left': (0, 1), 'lower right': (1, 0), 'lower left': (0, 0),
                'center right': (1, 0.5), 'center left': (0, 0.5)}


def _draw_inset(fig, ax, d, extras, spec, kind, overlay_data, n_series):
    """The region spec['inset'] of the figure, magnified in a box inside the axes: the same series (same colours),
    analysis layers and reference lines, without their texts; lines link the box to the region."""
    ins = spec['inset']
    x0, x1 = _ref_value(ins.get('xmin')), _ref_value(ins.get('xmax'))
    if x0 is None or x1 is None or x0 == x1:
        return
    x0, x1 = sorted((x0, x1))
    size = min(0.6, max(0.15, float(_num(ins.get('size')) or 40) / 100))
    hx, hy = INSET_PLACES.get(ins.get('where'), INSET_PLACES['upper right'])
    margin = 0.04
    left = margin + hx * (1 - size - 2 * margin)
    bottom = margin + hy * (1 - size - 2 * margin)
    axin = ax.inset_axes([left, bottom, size, size])
    axin.set_zorder(7)
    quiet = {**spec, 'overlays': [{**o, 'note': None, 'text': None} for o in spec['overlays']],
             'refs': [{**r, 'label': ''} for r in spec['refs']]}
    ser = Series(spec, None, n_series)                    # a fresh copy: the same colours in the same order
    for dd in sorted([d, *(extras or [])], key=lambda v: getattr(v, 'pos', 0)):
        PLOTTERS[kind](axin, dd, ser, d.spec['y'] if dd is d else dd.spec['y'])
    if kind in OVERLAY_KINDS:
        _draw_overlays(axin, quiet, ser, d.df, overlay_data)
    _draw_refs(fig, axin, quiet)
    a = spec['axes']
    if a['xscale'] in ('log', 'symlog'):
        axin.set_xscale(a['xscale'])
    if a['yscale'] in ('log', 'symlog'):
        axin.set_yscale(a['yscale'])
    axin.set_xlim(x0, x1)
    y0, y1 = _ref_value(ins.get('ymin')), _ref_value(ins.get('ymax'))
    if y0 is None or y1 is None or y0 == y1:
        y0, y1 = _visible_y(axin, x0, x1)
    if y0 is not None:
        axin.set_ylim(*sorted((y0, y1)))
    if a['invert_x']:
        axin.invert_xaxis()
    if a['invert_y']:
        axin.invert_yaxis()
    small = float(matplotlib.rcParams['xtick.labelsize'] if isinstance(matplotlib.rcParams['xtick.labelsize'], (int, float))
                  else spec['text']['tick_size']) * 0.85
    axin.tick_params(labelsize=small, length=2, pad=1.5)
    axin.set_xlabel('')
    axin.set_ylabel('')
    axin.set_title('')
    axin.patch.set_alpha(0.95)
    if ins.get('lines', True):
        ax.indicate_inset_zoom(axin, edgecolor='0.35', linewidth=0.6, alpha=0.9)
    # An automatic legend was placed before the box existed: move it to the other side.
    legend = ax.get_legend()
    if legend is not None and legend._loc == 0 and spec['legend'].get('pos') is None:
        side = {1: 'left', 0: 'right'}.get(hx, 'right')
        legend.set_loc({1: 'upper', 0: 'lower'}.get(hy, 'center') + ' ' + side if hy != 0.5 else 'center ' + side)


def _visible_y(ax, x0, x1):
    """(low, high) of the data drawn in ax between x0 and x1, with a 5 % margin, or (None, None)."""
    lo, hi = np.inf, -np.inf
    for line in ax.get_lines():
        if line.get_transform() != ax.transData:          # reference lines span the axes, not the data
            continue
        x, y = (np.asarray(v, dtype=float) for v in line.get_data())
        if x.size != y.size or not x.size:
            continue
        keep = (x >= x0) & (x <= x1) & np.isfinite(y)
        if keep.any():
            lo, hi = min(lo, y[keep].min()), max(hi, y[keep].max())
    for coll in ax.collections:
        off = np.asarray(coll.get_offsets(), dtype=float)
        if off.ndim == 2 and off.shape[0] and off.shape[1] == 2:
            keep = (off[:, 0] >= x0) & (off[:, 0] <= x1) & np.isfinite(off[:, 1])
            if keep.any():
                lo, hi = min(lo, off[keep, 1].min()), max(hi, off[keep, 1].max())
    for patch in ax.patches:                               # bars of a histogram
        try:
            bb = patch.get_bbox()
        except Exception:
            continue
        if bb.x1 >= x0 and bb.x0 <= x1:
            lo, hi = min(lo, bb.y0, bb.y1), max(hi, bb.y0, bb.y1)
    if not np.isfinite([lo, hi]).all():
        return None, None
    pad = (hi - lo) * 0.05 or abs(hi) * 0.05 or 1.0
    return lo - pad, hi + pad


def _norm_label(d, ycols):
    """Y label of normalised curves: the column's name marked as normalised, or "Normalised intensity"."""
    return d.lang['normalised'].format(name=ycols[0]) if len(ycols) == 1 else d.lang['norm_value']


def _draw_panel(fig, ax, d, ser, spec, kind, extras, overlay_data, title='', outer_x=True, outer_y=True,
                overlays=True, pid='', masked=None):
    """Draw one set of axes: main data, other files' series (extras), overlays, labels, ticks, limits, legend."""
    t = spec['text']
    weight = 'bold' if t['bold_labels'] else 'normal'
    ycols = d.spec['y']
    if kind in ('line', 'scatter', 'step', 'area', 'errorbar', 'regression', 'stem', 'polar', 'hexbin',
                'hist2d', 'contour', 'surface3d', 'scatter3d', 'waterfall') and not ycols \
            and not (kind in ('contour', 'surface3d') and not d.spec['z'] and _is_matrix(d.df)):   # a matrix: all
        raise SpecError('Choose at least one Y column.')
    result = None
    for dd in sorted([d, *(extras or [])], key=lambda v: getattr(v, 'pos', 0)):     # files in the order listed
        r = PLOTTERS[kind](ax, dd, ser, ycols if dd is d else dd.spec['y'])
        if dd is d:
            result = r
    if masked is not None and len(masked) and kind in MASKABLE_KINDS:
        _draw_masked(ax, d, masked, ycols, spec)
    if overlays and kind in OVERLAY_KINDS:
        _draw_overlays(ax, spec, ser, d.df, overlay_data)
    if overlays and kind in catalog.THREE_D_KINDS:
        _draw_overlays3d(ax, spec, ser, d.df, overlay_data)
    if overlays and kind not in catalog.THREE_D_KINDS:
        for n in spec['notes']:
            if not n.get('hidden'):
                color = n['color'] if re.fullmatch(r'#[0-9a-fA-F]{6}', str(n.get('color') or '')) else matplotlib.rcParams['text.color']
                _draw_note(ax, spec, str(n['text']), color, f'note:{n.get("id")}')

    xlabel, ylabel = t['xlabel'], t['ylabel']
    auto_x = d.spec['x'] or ''
    auto_y = ycols[0] if len(ycols) == 1 else ''
    if kind in ('hist', 'kde', 'ecdf'):
        auto_x = ycols[0] if len(ycols) == 1 else (d.spec['x'] or '')
        auto_y = result
    elif kind in ('box', 'violin', 'strip', 'swarm'):
        auto_x = d.spec['x'] if (d.spec['x'] and len(ycols) == 1) else ''
        auto_y = ycols[0] if len(ycols) == 1 else ''
    elif kind in ('bar', 'barh') and not ycols:
        auto_y = d.lang['count']
    elif getattr(ax, '_pp_matrix', False):          # a matrix: x along its columns, y its column of row coordinates
        auto_x, auto_y = 'x', d.spec['x'] or 'y'
    elif kind == 'heatmap' and not d.spec['z']:
        auto_x, auto_y = '', ''
    elif kind == 'corr' or kind == 'pie':
        auto_x = auto_y = ''
    elif kind == 'waterfall':
        auto_y = ''
    if normalizing(spec) and kind != 'waterfall':
        auto_y = _norm_label(d, ycols)
    if kind == 'barh':
        auto_x, auto_y = auto_y, auto_x
    if kind != 'pie':
        three_d = kind in catalog.THREE_D_KINDS
        ax.set_xlabel((xlabel or auto_x) if outer_x or three_d else '', fontweight=weight)
        ax.set_ylabel((ylabel or auto_y) if outer_y or three_d else '', fontweight=weight)
    if kind in catalog.THREE_D_KINDS:            # the vertical axis: Z, or the values of the curves
        auto_z = d.spec['z'] or (ycols[0] if kind == 'waterfall' and len(ycols) == 1 else d.lang['value'])
        if normalizing(spec) and kind == 'waterfall':
            auto_z = _norm_label(d, ycols)
        ax.set_zlabel(t['zlabel'] or auto_z, fontweight=weight)
    if title:
        ax.set_title(title, fontweight=weight, loc='left' if title.startswith('(') else 'center')

    cb = None
    if isinstance(result, tuple) and spec['style']['colorbar']:
        mappable, zlabel = result
        three_d = kind in catalog.THREE_D_KINDS
        cb = fig.colorbar(mappable, ax=ax, pad=0.15 if three_d else 0.02, aspect=25, shrink=0.7 if three_d else 1.0)
        if not three_d:                                   # in 3D the z axis already carries the label
            cb.set_label(t['zlabel'] or zlabel or '', fontweight=weight)
        cb.ax.tick_params(direction=spec['axes']['tick_direction'], labelsize=float(t['tick_size']))
        cb.outline.set_linewidth(float(spec['axes']['linewidth']))

    ax2 = None
    if spec['y2'] and kind in catalog.TWIN_KINDS and d.spec['y2']:
        ax2 = ax.twinx()
        PLOTTERS[kind](ax2, d, ser, d.spec['y2'])
        ax2.set_ylabel(t['y2label'] or (d.spec['y2'][0] if len(d.spec['y2']) == 1 else ''), fontweight=weight)
        _style_axes(ax2, spec, kind, twin=True)
        ax2.tick_params(which='both', left=False, right=True)
        lo, hi = _num(spec['axes']['y2min']), _num(spec['axes']['y2max'])
        if lo is not None or hi is not None:
            ax2.set_ylim(bottom=lo, top=hi)
        if spec['axes']['yscale'] == 'log':
            ax2.set_yscale('log')

    category_x = kind in ('bar', 'box', 'violin', 'strip', 'swarm')
    category_y = kind == 'barh'
    if kind in catalog.THREE_D_KINDS:
        _style_axes3d(ax, spec, kind)
    else:
        _style_axes(ax, spec, kind, twin=ax2, category_x=category_x, category_y=category_y)
        xlike = d.col(d.spec['x']) if d.spec['x'] and kind in catalog.TWIN_KINDS | {'area', 'stem', 'regression'} else None
        if kind not in NO_REF_KINDS:
            _draw_refs(fig, ax, spec, pid)
        _apply_limits(ax, spec, xlike, kind)

    handles, labels = ax.get_legend_handles_labels()
    if ax2 is not None:
        h2, l2 = ax2.get_legend_handles_labels()
        handles, labels = handles + h2, labels + l2
    if result != 'nolegend':
        _legend(fig, ax, spec, handles, labels, kind)
    _tag_texts(fig, ax, spec, pid, ax2, cb)
    _note_room(fig, ax, spec)
    _place_labels(fig, ax, spec)


def _pairplot(fig, d, ser, spec, weight):
    cols = spec['y'] or [c for c in d.df.columns if pd.api.types.is_numeric_dtype(d.df[c])][:5]
    if len(cols) < 2:
        raise SpecError('A pair plot needs at least two numeric columns.')
    cols = cols[:8]
    n = len(cols)
    axes = fig.subplots(n, n, squeeze=False)
    groups = d.groups()
    styles = [ser.next(None if g is None else f'{spec["hue"]}::{g}', str(g) if g is not None else '') for g, _ in groups]
    for i, yi in enumerate(cols):
        for j, xj in enumerate(cols):
            ax = axes[i, j]
            for (g, sub), st in zip(groups, styles):
                if i == j:
                    v = d.values(xj, sub)
                    ax.hist(v, bins=min(30, max(5, int(np.sqrt(max(1, len(v)))))), color=st['color'],
                            alpha=0.6 if len(groups) > 1 else 0.85, histtype='stepfilled')
                else:
                    x = d.numeric(xj, sub)
                    y = d.numeric(yi, sub)
                    ok = x.notna() & y.notna()
                    ax.scatter(x[ok], y[ok], s=max(1.0, st['markersize'] ** 2 / 3), color=st['color'], alpha=0.6,
                               linewidths=0, label=st['label'] if (i, j) == (1, 0) else None)
            ax.tick_params(which='both', direction=spec['axes']['tick_direction'], labelsize=float(spec['text']['tick_size']) * 0.85)
            if i < n - 1:
                ax.set_xticklabels([])
            else:
                ax.set_xlabel(xj, fontweight=weight)
                _move_text(fig, ax.xaxis.label, f'pair.x:{xj}', spec)
            if j > 0:
                ax.set_yticklabels([])
            else:
                ax.set_ylabel(yi, fontweight=weight)
                _move_text(fig, ax.yaxis.label, f'pair.y:{yi}', spec)
    if spec['text']['title']:
        _move_text(fig, fig.suptitle(spec['text']['title'], fontweight=weight), 'suptitle', spec, 'text.title')
    if spec['hue'] and spec['legend']['show'] != 'hide':
        handles, labels = axes[1, 0].get_legend_handles_labels()
        if handles:
            _tag_legend(fig.legend(handles, labels, loc='outside right upper', frameon=bool(spec['legend']['frame']),
                                   title=spec['legend']['title'] or spec['hue']))
    return fig


# ------------------------------------------------------------------ output
def series_colors(df, spec, overlay_data=None, extra_data=None):
    """{series key: colour} exactly as the figure draws them (other exports use it to match)."""
    spec = normalize_spec(spec)
    log = ColorLog()
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        with style_context(spec), rc_context(_rc(spec)):
            build_figure(df, spec, overlay_data, extra_data, log)
    return {e['key']: e['color'] for e in log.series}


def render(df, spec, fmt='png', dpi=None, overlay_data=None, extra_data=None, info=None, masked=None, panels=None):
    """Render to bytes. fmt: png, tiff, jpg, pdf, svg or eps.

    overlay_data: {overlay id: DataFrame}; extra_data: {extra id: DataFrame} (other files in the figure).
    info: dict that receives 'series': [{'key', 'label', 'color'} …] — the colours really used (ColorLog).
    """
    spec = normalize_spec(spec)
    fmt = fmt.lower()
    if fmt not in ('png', 'tiff', 'jpg', 'pdf', 'svg', 'eps'):
        raise SpecError(f'Unsupported export format: {fmt}')
    dpi = float(dpi or spec['figure']['dpi'] or 300)
    w, h = figure_size(spec)
    if fmt in ('png', 'tiff', 'jpg') and w * h * dpi * dpi > MAX_PIXELS:
        raise SpecError(f'{w * dpi:.0f} × {h * dpi:.0f} px is too large; lower the DPI or the size.')
    transparent = bool(spec['figure']['transparent']) and fmt not in ('jpg', 'eps')
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        with style_context(spec), rc_context(_rc(spec)):
            log = ColorLog()
            fig = build_figure(df, spec, overlay_data, extra_data, log, masked=masked, panels=panels)
            if info is not None:
                info['series'] = log.entries()
            buf = io.BytesIO()
            kw = {}
            if fmt == 'tiff':
                kw['pil_kwargs'] = {'compression': 'tiff_lzw'}
            elif fmt == 'jpg':
                kw['pil_kwargs'] = {'quality': 95}
            elif fmt == 'pdf':
                kw['metadata'] = {'Creator': 'pi-plotter'}
            fig.savefig(buf, format='jpeg' if fmt == 'jpg' else fmt, dpi=dpi, transparent=transparent,
                        facecolor='auto' if not transparent else 'none', **kw)
            if info is not None:
                # Measure the figure as it was saved: savefig puts the DPI back, and axis labels keep a
                # position in pixels from the last drawing, which would no longer match the image.
                fig.set_dpi(dpi)
                fig.draw_without_rendering()
                info['axes'] = axes_geometry(fig) if not panels else []
                info['movables'] = movables(fig)
                info['zoom'] = zoom_axes(fig) if not panels else []
                if panels:          # in a layout only its own texts move; each panel's are moved in its tab
                    info['movables'] = [m for m in info['movables'] if m['id'].startswith('panel:') or m['id'] == 'suptitle']
                info['face'] = mcolors.to_hex(fig.get_facecolor())
                if spec['kind'] in catalog.THREE_D_KINDS:
                    # The rotating preview reads mplot3d's projection, partly private to Matplotlib: when a version
                    # lacks a piece of it the page shows the static image (still exact) instead of failing to draw.
                    try:
                        info['view3d'] = view3d(fig)
                    except Exception as exc:            # noqa: BLE001 — any change inside mplot3d
                        info['view3d'] = None
                        info['view3d_error'] = f'{exc.__class__.__name__}: {exc}'
    return buf.getvalue()


# ------------------------------------------------------------------ rotatable 3D preview
PREVIEW_GRID = 48           # faces per side of a surface in the preview
PREVIEW_POINTS = 6000       # points of all 3D scatters together
PREVIEW_LINE = 1500         # points per 3D line
PREVIEW_TRIANGLES = 6000


def _thin(n, most):
    """Indices that keep at most `most` of n items, evenly spread (first and last kept)."""
    if n <= most:
        return np.arange(n)
    return np.unique(np.linspace(0, n - 1, most).round().astype(int))


def _coords(*arrays):
    """Lists for JSON, with None where a value is missing (a break in a line)."""
    return [[None if not np.isfinite(v) else round(float(v), 6) for v in np.asarray(a, dtype=float).ravel()]
            for a in arrays]


def _scaled_limits3d(ax):
    """(xmin, xmax, ymin, ymax, zmin, zmax) of 3D axes through each axis' scale, from public calls only: what
    Axes3D._get_scaled_limits gives in Matplotlib ≥ 3.11, which earlier versions (3.10 included) do not have."""
    out = []
    for axis, lims in ((ax.xaxis, ax.get_xlim3d()), (ax.yaxis, ax.get_ylim3d()), (ax.zaxis, ax.get_zlim3d())):
        out.extend(axis.get_transform().transform(np.asarray(lims, dtype=float)))
    return out


def view3d(fig):
    """What the page needs to rotate the 3D axes of a drawn figure smoothly while the mouse drags
    (web/view3d.js): for each 3D axes the inputs of mplot3d's projection (Axes3D.get_proj) and the
    map from projected coordinates to the image, plus a light copy of what the axes show, in the
    colours drawn. Call after the figure is drawn (positions and limits are then final)."""
    from matplotlib.colors import to_hex
    W, H = fig.bbox.width, fig.bbox.height
    renderer = fig._get_renderer()           # the figure may have no Agg canvas of its own

    def frac(bb):            # display box → [left, top, right, bottom] fractions from the top left
        return [float(bb.x0 / W), float(1 - bb.y1 / H), float(bb.x1 / W), float(1 - bb.y0 / H)]

    # What the preview must leave visible: colour bars and other 2D axes, legends, titles.
    keep = []
    for ax in fig.axes:
        if ax.name != '3d' and ax.get_visible():
            keep.append(frac(ax.get_tightbbox(renderer)))
        legend = ax.get_legend()
        if legend is not None and legend.get_visible():
            keep.append(frac(legend.get_window_extent(renderer)))
        if ax.name == '3d':
            for title in (ax.title, ax._left_title, ax._right_title):
                if title.get_text() and title.get_visible():
                    keep.append(frac(title.get_window_extent(renderer)))
    for artist in [*fig.legends, *fig.texts, getattr(fig, '_suptitle', None)]:
        if artist is not None and artist.get_visible():
            keep.append(frac(artist.get_window_extent(renderer)))
    out = []
    for ax in fig.axes:
        if ax.name != '3d' or not ax.get_visible():
            continue
        o, ex, ey = ax.transData.transform([(0, 0), (1, 0), (0, 1)])
        x0, y0, x1, y1 = ax.get_position().extents
        layers = []
        budget = PREVIEW_POINTS
        for col in ax.collections:
            mesh = getattr(col, '_pp_mesh', None)
            if mesh and mesh[0] in ('grid', 'wire'):
                X, Y, Z = mesh[1:]
                r, c = _thin(Z.shape[0], PREVIEW_GRID + 1), _thin(Z.shape[1], PREVIEW_GRID + 1)
                X, Y, Z = X[np.ix_(r, c)], Y[np.ix_(r, c)], Z[np.ix_(r, c)]
                layer = {'type': mesh[0], 'rows': int(Z.shape[0]), 'cols': int(Z.shape[1])}
                layer['x'], layer['y'], layer['z'] = _coords(X, Y, Z)
                if mesh[0] == 'grid':
                    face = (Z[:-1, :-1] + Z[1:, :-1] + Z[:-1, 1:] + Z[1:, 1:]) / 4
                    layer['colors'] = [to_hex(c) for c in col.to_rgba(face.ravel())]
                else:
                    layer['color'] = to_hex(col.get_edgecolor()[0])
                layers.append(layer)
            elif mesh and mesh[0] in ('tri', 'triwire'):
                from matplotlib.tri import Triangulation
                x, y, z = (np.asarray(a, dtype=float) for a in mesh[1:])
                idx = _thin(x.size, PREVIEW_TRIANGLES // 2)
                x, y, z = x[idx], y[idx], z[idx]
                tri = Triangulation(x, y).triangles
                layer = {'type': mesh[0], 'triangles': tri.tolist()}
                layer['x'], layer['y'], layer['z'] = _coords(x, y, z)
                if mesh[0] == 'tri':
                    layer['colors'] = [to_hex(c) for c in col.to_rgba(z[tri].mean(axis=1))]
                else:
                    layer['color'] = to_hex(col.get_edgecolor()[0])
                layers.append(layer)
            elif hasattr(col, '_offsets3d'):                   # a 3D scatter
                xs, ys, zs = (np.ma.filled(np.ma.asarray(a, dtype=float), np.nan) for a in col._offsets3d)
                idx = _thin(xs.size, max(50, budget))
                budget -= idx.size
                fc = col.get_facecolor()
                sizes = col.get_sizes()
                layer = {'type': 'points', 'size': float(np.sqrt(sizes[0])) if len(sizes) else 6.0,
                         'alpha': float(fc[0][3]) if len(fc) else 1.0}
                layer['x'], layer['y'], layer['z'] = _coords(xs[idx], ys[idx], zs[idx])
                if len(fc) > 1:
                    layer['colors'] = [to_hex(fc[i]) for i in idx]
                else:
                    layer['color'] = to_hex(fc[0]) if len(fc) else '#000000'
                layers.append(layer)
        for line in ax.lines:
            if not hasattr(line, 'get_data_3d') or not line.get_visible():
                continue
            xs, ys, zs = (np.asarray(a, dtype=float) for a in line.get_data_3d())
            idx = _thin(xs.size, PREVIEW_LINE)
            ls = line.get_linestyle()
            layer = {'type': 'line' if ls not in ('None', 'none', '', ' ') else 'points',
                     'color': to_hex(line.get_color()), 'width': float(line.get_linewidth()),
                     'size': float(line.get_markersize()), 'alpha': float(line.get_alpha() or 1.0)}
            if getattr(line, '_pp_front', False):          # an analysis layer: in front of the surface, edged
                layer['front'] = True
            layer['x'], layer['y'], layer['z'] = _coords(xs[idx], ys[idx], zs[idx])
            layers.append(layer)
        pane = [to_hex(a.pane.get_facecolor(), keep_alpha=True) for a in (ax.xaxis, ax.yaxis, ax.zaxis)]
        # How far mplot3d moves each axis label from the cube (axis3d.Axis._draw_ticks / _update_label_position).
        ax_points = 72 * float(sum(fig.dpi_scale_trans.inverted().transform(ax.bbox.size)))
        label_shift = [(a.labelpad + 21.0) * 48 / ax_points for a in (ax.xaxis, ax.yaxis, ax.zaxis)]
        axis_info = []
        for a in (ax.xaxis, ax.yaxis, ax.zaxis):
            ticks = a._update_ticks()           # the ticks inside the limits, as last drawn
            first = ticks[0] if ticks else None
            axis_info.append({
                'ticks': [float(t.get_loc()) for t in ticks],
                'ticklabels': [t.label1.get_text() if t.label1.get_visible() else '' for t in ticks],
                'tick_shift': ((first.get_pad() if first else 3.5) + 8.0) * 48 / ax_points,
                'tick_size': float(first.label1.get_fontsize()) if first else 10.0,
                'tick_color': to_hex(first.label1.get_color()) if first else '#000000',
                'tick_width': float(a._axinfo['tick']['linewidth'][True]),
                'grid': ({'color': to_hex(a._axinfo['grid']['color']), 'width': float(a._axinfo['grid']['linewidth'])}
                         if ax._draw_grid else None),
                'line': {'color': to_hex(a.line.get_color()), 'width': float(a.line.get_linewidth())},
            })
        out.append({
            'limits': [round(float(v), 9) for v in _scaled_limits3d(ax)],
            'box': [float(v) for v in ax._roll_to_vertical(ax._box_aspect)],
            'dist': float(ax._dist), 'focal': float(ax._focal_length) if np.isfinite(ax._focal_length) else None,
            'elev': float(ax.elev), 'azim': float(ax.azim), 'roll': float(ax.roll),
            # projected (px, py) → fraction of the image from its top left corner
            'affine': [(ex[0] - o[0]) / W, (ey[0] - o[0]) / W, o[0] / W,
                       -(ex[1] - o[1]) / H, -(ey[1] - o[1]) / H, 1 - o[1] / H],
            'bbox': [float(x0), float(1 - y1), float(x1), float(1 - y0)],
            'face': to_hex(ax.get_facecolor()) if ax.get_facecolor()[3] > 0 else to_hex(fig.get_facecolor()),
            'pane': pane, 'edge': to_hex(ax.xaxis.pane.get_edgecolor()),
            'text': to_hex(ax.xaxis.label.get_color()),
            'labels': [ax.get_xlabel(), ax.get_ylabel(), ax.get_zlabel()], 'label_shift': label_shift,
            'label_rotate': [bool(a.get_rotate_label(a.label.get_text())) for a in (ax.xaxis, ax.yaxis, ax.zaxis)],
            'axis': axis_info,
            'label_size': float(ax.xaxis.label.get_fontsize()),
            'layers': layers,
        })
    if not out:
        return None
    return {'axes': out, 'size_in': [round(float(v), 4) for v in fig.get_size_inches()],
            'face': to_hex(fig.get_facecolor()), 'keep': keep}


def axes_geometry(fig):
    """Where each set of data axes lies in the drawn image, so a click becomes data x, y:
    [{'box': [x0, y0, x1, y1] (fractions of the figure, from the bottom left), 'xlim', 'ylim', 'xscale', 'yscale'}];
    a scale is 'linear', 'log'… or, for an axis with breaks, {'cuts', 'gap'}.
    Colour bars, polar axes and second y axes (same box as the first) are left out."""
    out = []
    for ax in fig.axes:
        if ax.name != 'rectilinear' or ax.get_label() == '<colorbar>' or not ax.get_visible():
            continue
        box = [round(float(v), 5) for v in ax.get_position().extents]
        if any(g['box'] == box for g in out):
            continue
        out.append({'box': box, 'xlim': [float(v) for v in ax.get_xlim()], 'ylim': [float(v) for v in ax.get_ylim()],
                    # an axis with breaks: {'cuts': [[lo, hi], …], 'gap': width} (see break_functions), with
                    # 'knots': [[data…], [drawn…]] when its sides have scales of their own (knot_functions)
                    'xscale': getattr(ax.xaxis, '_pp_break', None) or ax.get_xscale(),
                    'yscale': getattr(ax.yaxis, '_pp_break', None) or ax.get_yscale(),
                    # dates: x is in days since 1970 (Matplotlib's epoch), limits are written as dates
                    'xdate': isinstance(ax.xaxis.get_major_formatter(), (mdates.AutoDateFormatter, mdates.ConciseDateFormatter,
                                                                         mdates.DateFormatter))})
    return out


MAX_MOVABLES = 400


def movables(fig):
    """The texts the user can drag and rewrite on the preview (named by _move_text, _place_labels, _tag_legend):
    [{'id', 'kind': 'text' | 'label' | 'legend', 'box': [x0, y0, x1, y1] (fractions of the figure from the bottom
    left), 'offset': [dx, dy] points already applied, 'text': what it says, 'field': where the specification keeps
    it (None: spec['texts']), 'anchor': the point a value label belongs to, 'ref': a legend's axes box}]."""
    from matplotlib.legend import Legend
    from matplotlib.text import Text
    renderer = fig._get_renderer()
    W, H = fig.bbox.width, fig.bbox.height
    frac = lambda bb: [round(float(v), 5) for v in (bb.x0 / W, bb.y0 / H, bb.x1 / W, bb.y1 / H)]  # noqa: E731
    first = next((ax for ax in fig.axes if ax.get_visible() and ax.get_label() != '<colorbar>'), None)
    out = []
    for artist in dict.fromkeys(fig.findobj(lambda a: hasattr(a, '_pp_id'))):
        if len(out) >= MAX_MOVABLES or not artist.get_visible():
            continue
        extra, kind = {}, 'text'
        if isinstance(artist, Legend):
            parent = artist.axes if artist.axes is not None else first
            if parent is None:
                continue
            kind, text = 'legend', artist.get_title().get_text()
            extra['ref'] = frac(parent.bbox)
            bb = artist.get_window_extent(renderer)
        elif getattr(artist, '_pp_label', False):            # a value label: listed while its point is in view
            ax = artist.axes
            p = ax.transData.transform(artist.xy)
            if not (np.isfinite(p).all() and ax.bbox.x0 - 1 <= p[0] <= ax.bbox.x1 + 1 and ax.bbox.y0 - 1 <= p[1] <= ax.bbox.y1 + 1):
                continue
            artist.update_positions(renderer)
            kind, text = 'label', artist.get_text()
            extra['anchor'] = [float(p[0] / W), float(p[1] / H)]
            bb = Text.get_window_extent(artist, renderer)   # the text alone, without its leader line
        else:
            text = artist.get_text()
            if not text:
                continue
            bb = artist.get_window_extent(renderer)
        if not (bb.width > 0 and bb.height > 0 and np.isfinite(bb.extents).all()):
            continue
        out.append({'id': artist._pp_id, 'kind': kind, 'box': frac(bb), 'text': text,
                    'field': getattr(artist, '_pp_field', None),
                    'offset': [float(v) for v in getattr(artist, '_pp_offset', (0, 0))], **extra})
    return out


def zoom_axes(fig):
    """Axes zoomed with the mouse wheel rather than a box: polar (the radius) and 3D (the three ranges)."""
    W, H = fig.bbox.width, fig.bbox.height
    out = []
    for ax in fig.axes:
        if not ax.get_visible() or ax.name not in ('polar', '3d'):
            continue
        bb = ax.bbox
        item = {'type': ax.name, 'box': [float(bb.x0 / W), float(bb.y0 / H), float(bb.x1 / W), float(bb.y1 / H)]}
        if ax.name == 'polar':
            item['rlim'] = [float(v) for v in ax.get_ylim()]
        else:
            item.update(xlim=[float(v) for v in ax.get_xlim()], ylim=[float(v) for v in ax.get_ylim()],
                        zlim=[float(v) for v in ax.get_zlim()])
        out.append(item)
    return out


if __name__ == '__main__':
    import sys
    print(__doc__, file=sys.stderr)
