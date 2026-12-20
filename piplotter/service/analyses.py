"""Analyses and plugins: the list, the advice, one run, the same run on many files (batch), the plugin editor."""
import math
import numbers
import secrets
import traceback

from ..modules import canonical
from .common import MAX_BATCH_FILES, ApiError


def _same_columns(plugin, params, df):
    """A result computed again on a new version of its table (strict): the columns it was made from must still be
    there — an analysis quietly falling back to another column would give numbers that look current but are not."""
    for prm in plugin.get('params', []):
        if prm.get('type') not in ('column', 'columns'):
            continue
        v = params.get(prm['id'])
        gone = [c for c in (v if isinstance(v, list) else [v]) if isinstance(c, str) and c and c not in df.columns]
        if gone:
            raise ApiError('The table no longer has the column ' + ', '.join(f'“{c}”' for c in gone)
                           + ' this result was made from.', 422, 'column_gone')


def _keyed_values(res):
    """[{key, value, error}] of the numbers an analysis keeps under fixed names (fitted parameters, R²…), offered
    for a box of values in the figure."""
    num = lambda v: isinstance(v, numbers.Real) and not isinstance(v, bool) and math.isfinite(v)   # noqa: E731
    return [{'key': k, 'value': float(v), 'error': float(e) if num(e) else None}
            for k, (v, e) in res.out.items() if num(v)]


def _batch_numbers(res, limit=200):
    """The numbers of one result for its row of a batch: the values it keeps for recipes (fitted parameters with
    their errors, R²…, under fixed names), else its summary, else its first table (one row as it is, more rows
    flattened as "row · column")."""
    def number(v):
        return isinstance(v, numbers.Real) and not isinstance(v, bool) and math.isfinite(v)   # numpy too
    out = {}
    for key, (value, error) in res.out.items():
        if number(value):
            out[key] = float(value)
            if number(error):
                out[f'σ({key})'] = float(error)
    if not out:
        for entry in res.summary:
            label = entry['label'] + (f' ({entry["unit"]})' if entry['unit'] else '')
            out[label] = entry['value']
            if entry['error'] is not None:
                out[f'σ({label})'] = entry['error']
    if not out and res.tables:
        tb = res.tables[0]
        for r in tb['rows'][:limit]:
            for col, v in zip(tb['columns'], r):
                if number(v):
                    out[col if len(tb['rows']) == 1 else f'{r[0]} · {col}'] = v
    return dict(list(out.items())[:limit])


def _follow_columns(params, given, main, f, columns=None):
    """Parameters of a batch for one file, and how each column was found: (values, mapping, missing).

    A column chosen as the figure's X, one of its Y or its Y error becomes the file's own: the same name when the file
    draws it too (its columns may come in another order), else the file's column in the same place (X, the n-th Y, Y
    error) — said in the mapping as "by position", since the name differs. A file with no column in that place is not
    given another one: the column is missing and the file is left out with the reason (before 0.2.13 the file's first
    Y was used, so a fit could describe the wrong sample). f['columns'] {requested: used} are mappings the user
    approved; they win. Other names are used as they are. columns: the file's columns, to check every name used.
    mapping: [{'parameter', 'requested', 'used', 'how'}], how one of 'same', 'position', 'approved', 'missing'."""
    mx, my, me, fy = main.get('x'), list(main.get('y') or []), main.get('yerr'), list(f.get('y') or [])
    approved = {str(k): v for k, v in (f.get('columns') or {}).items() if isinstance(v, str) and v}
    have = set(columns) if columns is not None else None

    def follow(v):
        if not isinstance(v, str) or not v:
            return v, None
        if v in approved:
            return approved[v], 'approved'
        if v == mx and f.get('x'):
            return f['x'], 'same' if f['x'] == v else 'position'
        if v == me and f.get('yerr'):
            return f['yerr'], 'same' if f['yerr'] == v else 'position'
        if v in my:
            if v in fy:                                    # the file draws a column of that name: that one
                return v, 'same'
            i = my.index(v)
            if i < len(fy):
                return fy[i], 'position'
            return v, 'missing'                            # no column in that place: never another one
        if v == me or (have is not None and v not in have):
            return v, 'same' if have is not None and v in have else 'missing'
        return v, 'same'
    out, mapping = dict(given), []
    for prm in params:
        v = out.get(prm['id'])
        if prm['type'] == 'column':
            used, how = follow(v)
            out[prm['id']] = used
            if how:
                mapping.append({'parameter': prm['id'], 'requested': v, 'used': used, 'how': how})
        elif prm['type'] == 'columns' and isinstance(v, list):
            found = []
            for c in v:
                used, how = follow(c)
                found.append(used)
                if how:
                    mapping.append({'parameter': prm['id'], 'requested': c, 'used': used, 'how': how})
            out[prm['id']] = list(dict.fromkeys(found))
    if have is not None:                                   # a name the file does not have is missing whatever its route
        for m in mapping:
            if m['how'] != 'missing' and m['used'] not in have:
                m['how'] = 'missing'
    missing = [m for m in mapping if m['how'] == 'missing']
    return out, mapping, missing


def _missing_reason(missing, f, tr):
    """Why a file of a batch is left out: the columns it has no counterpart for."""
    names = ', '.join(f'“{m["requested"]}”' for m in missing)
    ys = ', '.join(f.get('y') or []) or '—'
    return tr(f'No column for {names} in this file (its Y columns: {ys}); it is left out rather than given another '
              'column.',
              f'Nessuna colonna per {names} in questo file (le sue colonne Y: {ys}); è escluso invece di usarne '
              'un’altra.')


_NORMALISED_NOTE = {
    'en': 'The curves of the figure are normalised (Normalise card): these numbers are those of the normalised curves.',
    'it': 'Le curve del grafico sono normalizzate (scheda Normalizza): questi numeri sono quelli delle curve normalizzate.',
}


def _on_normalised(spec, params):
    """Whether the analysis read a curve the figure normalises (one of its Y columns is among the parameters)."""
    from ..plotting import normalizing
    if normalizing(spec) is None:
        return False
    ys = {c for key in ('y', 'y2') for c in ([spec[key]] if isinstance(spec.get(key), str) else spec.get(key) or [])}
    used = {c for v in params.values() for c in (v if isinstance(v, list) else [v]) if isinstance(c, str)}
    return bool(ys & used)


def _plugin_message(exc, plugin):
    """Error text for a failed analysis; for user plugins include the failing line of their file."""
    msg = f'{exc.__class__.__name__}: {exc}' if not str(exc).startswith(exc.__class__.__name__) else str(exc)
    if isinstance(exc, (ValueError,)) and exc.__class__.__name__ in ('ValueError', 'PluginError'):
        msg = str(exc)
    tb = traceback.extract_tb(exc.__traceback__)
    lines = [f for f in tb if f.filename == plugin.get('path')]
    if lines and plugin.get('source') == 'user':
        msg += f' ({plugin["file"]}, line {lines[-1].lineno})'
    return msg


class AnalysesArea:
    # -------------------------------------------------------------- analyses & plugins
    def plugin_manager(self):
        self.modules.require(self.modules.core_ids())
        if self._plugins is None:
            from ..plugins import PluginManager
            self._plugins = PluginManager()
        return self._plugins

    def analyses(self):
        return self.plugin_manager().describe(missing=self.modules.missing, blocked=self.modules.unusable)

    def figure_files(self, ds, spec):
        """The files of the figure for ctx.files: the analysed one first, then the other enabled files in the order
        of the list, each with its x and y columns (excluded rows left out)."""
        from ..plotting import figure_data
        from ..tables import kept
        extras = [e for e in spec.get('extra') or [] if isinstance(e, dict) and e.get('enabled', True)]
        try:
            frames = self.extra_data(spec) if extras else {}
        except Exception:
            frames = {}
        main, frames, _ = figure_data(kept(ds['df']), spec, frames)          # the curves as drawn (normalised)
        out = [{'name': ds['name'], 'df': main, 'x': spec.get('x') or None,
                'y': [c for c in spec.get('y') or [] if c in ds['df'].columns], 'main': True,
                'yerr': spec.get('yerr') if spec.get('yerr') in ds['df'].columns else None}]
        for e in sorted(extras, key=lambda e: e.get('pos') or 0):
            frame = frames.get(e.get('id'))
            if frame is not None:
                out.append({'name': str(e.get('name') or e.get('id')), 'df': frame, 'x': e.get('x') or None,
                            'y': [c for c in e.get('y') or [] if c in frame.columns], 'main': False,
                            'yerr': e.get('yerr') if e.get('yerr') in frame.columns else None})
        return out

    def lineage_of(self, source):
        """The steps that made the data (sources.lineage), with the names a person reads: the file's, the
        analysis'. Empty when the source cannot be read."""
        from .. import sources
        try:
            steps = sources.lineage(source)
        except sources.SourceError:
            return []
        plugins = self._plugins.plugins if self._plugins is not None else {}

        def named(s):
            if s['step'] in ('file', 'digitize'):
                return {**s, 'name': (self.files.get(str(s['file_id'])) or {}).get('name') or str(s['file_id'])}
            if s['step'] in ('analysis', 'batch'):
                p = plugins.get(s['analysis'])
                s = {**s, 'name': p['name'] if p else {'en': s['analysis'], 'it': s['analysis']}}
            if s['step'] == 'batch':
                s['files'] = [{**f, 'lineage': [named(x) for x in f['lineage']]} for f in s['files']]
            return s
        return [named(s) for s in steps]

    def suggest_analyses(self, body):
        """Analyses that suit the figure on screen (advisor.py), best first, with the reason and starting values."""
        ds = self.dataset(body.get('dataset_id'))
        from .. import advisor
        spec = body.get('spec') or {}
        files = 1 + sum(1 for e in spec.get('extra') or [] if isinstance(e, dict) and e.get('enabled', True))
        out = advisor.advise(spec, ds['columns'], ds['df'], self.plugin_manager().plugins, n_files=files)
        out['facts'] = {k: v for k, v in out['facts'].items() if k in ('kind', 'xkind', 'decays', 'curves')}
        return out

    def _runnable(self, body):
        """(manager, plugin, lang) for a request that runs an analysis: the plugin found, its modules installed
        and importing, the language of its texts. Shared by run_analysis and batch_analysis."""
        from ..plugins import PluginError
        pm = self.plugin_manager()
        try:
            plugin = pm.get(str(body.get('id')))
        except PluginError as exc:
            raise ApiError(str(exc), 404, 'plugin')
        self.modules.require(self.modules.core_ids() + plugin['requires'])
        blocked = self.modules.unusable(plugin['requires'], plugin['imports'])
        if blocked:
            raise ApiError('This analysis needs modules that do not import: '
                           + '; '.join(f'{name} ({error})' for name, error in blocked), 409, 'blocked_module')
        lang = body.get('lang') if body.get('lang') in ('en', 'it') else 'en'
        return pm, plugin, lang

    def run_analysis(self, body):
        from ..plugins import PluginError
        ds = self.dataset(body.get('dataset_id'))
        pm, plugin, lang = self._runnable(body)
        spec = body.get('spec') or {}
        if body.get('strict'):
            _same_columns(plugin, body.get('params') or {}, ds['df'])
        from ..plotting import SpecError, figure_data
        from ..tables import kept                              # rows the user excluded stay out of every analysis
        try:
            df = figure_data(kept(ds['df']), spec)[0]          # normalised curves: analysed as they are drawn
            files = self.figure_files(ds, spec)
        except SpecError as exc:                               # a curve that cannot be normalised: said as the figure says it
            raise ApiError(str(exc), 422, 'spec', key=exc.key, values=exc.values)
        try:
            plugin, values, res = pm.run(plugin['id'], df, body.get('params') or {}, lang, spec, files=files)
        except (PluginError, ValueError, KeyError, TypeError, ZeroDivisionError, RuntimeError, ArithmeticError) as exc:
            raise ApiError(_plugin_message(exc, plugin), 422, 'analysis')
        except ImportError as exc:
            raise ApiError(f'A module is missing: {exc}', 409, 'import_error')
        except Exception as exc:
            traceback.print_exc()
            raise ApiError(_plugin_message(exc, plugin), 422, 'analysis')
        texts = res.texts
        if _on_normalised(spec, values):
            texts = [*texts, _NORMALISED_NOTE['it' if lang == 'it' else 'en']]
        out = {'plugin': {'id': plugin['id'], 'name': plugin['name'], 'source': plugin['source'], 'file': plugin['file']},
               'params': values, 'summary': res.summary, 'tables': res.tables, 'texts': texts,
               'references': list(dict.fromkeys(res.refs + self.modules.user_citations(plugin['requires']))),
               'dataset': None, 'plot': res.plot, 'values': _keyed_values(res)}
        from ..readers import tidy
        source = {'analysis': plugin['id'], 'params': values, 'parent': ds['source'], 'spec': spec, 'lang': lang}
        refs = ds.get('references', []) + out['references']
        title = res.name or plugin['name'][lang]
        out['overlays'] = []
        for k, ov in enumerate(res.overlays):
            reg = self._register(ov['frame'], f'{ds["name"]} › {title} · {ov["label"]}', {**source, 'overlay': k}, {},
                                 references=refs)
            reg.pop('preview', None)
            out['overlays'].append({
                'dataset': reg, 'source': {**source, 'overlay': k}, 'dataset_id': reg['dataset_id'],
                'x': ov['x'], 'y': ov['y'], 'lo': ov['lo'], 'hi': ov['hi'], 'label': ov['label'],
                'band_label': ov['band_label'], 'style': ov['style'], 'band': bool(ov['lo'] and ov['hi']),
                'on_figure': ov.get('on_figure', True), 'text': ov.get('text'), 'note': ov.get('note'), 'z': ov.get('z'),
                'text_max': ov.get('text_max'), 'text_rank': ov.get('text_rank'),
                'text_vertical': ov.get('text_vertical') or False,
                'id': secrets.token_hex(5), 'references': out['references']})
        out['analysed_dataset'] = str(body.get('dataset_id'))
        out['source'] = source                              # how to compute it again (on a new version of the table)
        out['lineage'] = self.lineage_of(source)            # where it comes from (the panel's "Where it comes from")
        if res.frame is not None and len(res.frame.columns):
            name = f'{ds["name"]} › {title}'
            out['dataset'] = self._register(tidy(res.frame.copy()), name, source, {}, references=refs)
            plot = dict(res.plot or {})
            if plot.get('overlays'):         # {'ref': k} → the k-th overlay of this result
                resolved = []
                for o in plot['overlays']:
                    if isinstance(o, dict) and 'ref' in o and int(o['ref']) < len(out['overlays']):
                        base = {k: v for k, v in out['overlays'][int(o['ref'])].items() if k != 'dataset'}
                        resolved.append({**base, **{k: v for k, v in o.items() if k != 'ref'}})
                plot['overlays'] = resolved
            out['plot'] = plot
        return out

    def batch_analysis(self, body):
        """The same analysis on many files (Origin's Batch Processing): one row per file with the numbers of its
        summary, value and error; files where it fails are listed apart instead of stopping the others.

        Column parameters follow each file: a column chosen as the figure's X (one of its Y, its Y error) becomes
        that file's own X (Y, Y error), as the figure draws it; other names are used as they are. The table is a
        data set rebuilt from its source like any other (projects), so it can be plotted and exported."""
        from ..plotting import figure_data
        from ..plugins import _cell
        from ..readers import tidy
        from ..tables import kept
        import pandas as pd
        pm, plugin, lang = self._runnable(body)
        tr = lambda en, it: it if lang == 'it' else en          # noqa: E731
        spec = body.get('spec') or {}
        main = body.get('main') or {'x': spec.get('x'), 'y': spec.get('y') or [], 'yerr': spec.get('yerr')}
        files = [f for f in body.get('files') or [] if isinstance(f, dict)]
        if not files:
            raise ApiError(tr('No files to analyse.', 'Nessun file da analizzare.'), 400, 'batch')
        if len(files) > MAX_BATCH_FILES:
            raise ApiError(tr(f'At most {MAX_BATCH_FILES} files in one batch.',
                              f'Al massimo {MAX_BATCH_FILES} file in una serie.'), 400, 'batch')
        params = body.get('params') or {}
        preview = bool(body.get('preview'))         # only how the columns of each file are found, nothing is run
        name_col, rows, failed, refs, used = tr('file', 'file'), [], [], [], []
        how_text = {'same': tr('same name', 'stesso nome'), 'position': tr('by position (other name)',
                                                                         'per posizione (altro nome)'),
                    'approved': tr('approved', 'approvata'), 'missing': tr('missing', 'manca')}
        mapping_rows, peak_rows = [], []
        for k, f in enumerate(files, 1):
            name = str(f.get('name') or f'#{k}')
            fspec = {**spec, 'x': f.get('x') or None, 'y': list(f.get('y') or []), 'yerr': f.get('yerr') or None,
                     'extra': [], 'overlays': []}
            temp = None
            try:
                ds, temp = self._batch_dataset(f)
                df = figure_data(kept(ds['df']), fspec)[0]
                one = [{'name': ds['name'], 'df': df, 'x': fspec['x'],
                        'y': [c for c in fspec['y'] if c in df.columns], 'main': True,
                        'yerr': fspec['yerr'] if fspec['yerr'] in df.columns else None}]
                values, mapping, missing = _follow_columns(plugin['params'], params, main, f, df.columns)
                mapping_rows.extend([k, name, m['parameter'], m['requested'], m['used'], how_text[m['how']]]
                                    for m in mapping)
                if missing:
                    raise ApiError(_missing_reason(missing, f, tr), 422, 'column_missing')
                if preview:
                    continue
                _, _, res = pm.run(plugin['id'], df, values, lang, fspec, files=one)
            except ImportError as exc:
                raise ApiError(f'A module is missing: {exc}', 409, 'import_error')
            except ApiError as exc:
                failed.append([name, str(exc)])
                continue
            except Exception as exc:              # one file that does not fit the analysis does not stop the rest
                failed.append([name, _plugin_message(exc, plugin)])
                continue
            finally:
                if temp:                          # read only for this batch (a file of a folder): not kept
                    with self.lock:
                        self.datasets.pop(temp, None)
            row = {'#': k, name_col: name, **_batch_numbers(res)}
            rows.append(row)
            peaks = res.get('peaks')
            if isinstance(peaks, list) and all(isinstance(pk, dict) for pk in peaks):
                # Every peak of every file with all its numbers (centre, height, FWHM, area, area %, their errors):
                # the row of the file keeps only a few. Peaks are numbered within each file, in order of position;
                # no peak is matched to another file's.
                extra = {tr('shape', 'forma'): res.get('shape'), tr('baseline', 'linea di base'): res.get('baseline_method')}
                peak_rows.extend({'#': k, name_col: name, **{(tr('peak', 'picco') if c == '#' else c): v
                                                             for c, v in pk.items()}, **extra} for pk in peaks)
            refs.extend(r for r in res.refs if r not in refs)
            used.append({'source': ds['source'], 'name': name, 'x': fspec['x'], 'y': fspec['y'], 'yerr': fspec['yerr'],
                         **({'columns': f['columns']} if f.get('columns') else {})})
        mapping_table = {'title': tr('Columns used in each file', 'Colonne usate in ogni file'),
                         'columns': ['#', name_col, tr('parameter', 'parametro'), tr('requested', 'richiesta'),
                                     tr('used', 'usata'), tr('how', 'come')], 'rows': mapping_rows}
        if preview:
            return {'mapping': mapping_table, 'failed': failed,
                    'unsure': sum(1 for r in mapping_rows if r[5] == how_text['position']),
                    'files': len(files)}
        if not rows:
            raise ApiError(tr('The analysis failed on every file: ', 'L’analisi non riesce su nessun file: ')
                           + '; '.join(f'{n}: {m}' for n, m in failed), 422, 'analysis')
        frame = pd.DataFrame(rows)
        title = plugin['name'][lang]
        out = {'plugin': {'id': plugin['id'], 'name': plugin['name'], 'source': plugin['source'], 'file': plugin['file']},
               'params': params, 'summary': [], 'overlays': [], 'analysed_dataset': f'batch:{plugin["id"]}',
               'texts': [tr(f'{title}: {len(rows)} of {len(files)} files.', f'{title}: {len(rows)} file su {len(files)}.')],
               'tables': [{'title': tr('One row per file', 'Una riga per file'), 'columns': [str(c) for c in frame.columns],
                           'rows': [[_cell(v) for v in r] for r in frame.itertuples(index=False, name=None)]}],
               'references': list(dict.fromkeys(refs + self.modules.user_citations(plugin['requires'])))}
        if failed:
            out['tables'].append({'title': tr('Files where it failed', 'File su cui non riesce'),
                                  'columns': [name_col, tr('reason', 'motivo')], 'rows': failed})
        if peak_rows:
            peaks = pd.DataFrame(peak_rows)
            out['tables'].insert(1, {'title': tr('One row per peak (numbered within each file)',
                                                 'Una riga per picco (numerati in ogni file)'),
                                     'columns': [str(c) for c in peaks.columns],
                                     'rows': [[_cell(v) for v in r] for r in peaks.itertuples(index=False, name=None)]})
        if any(r[5] != how_text['same'] for r in mapping_rows):     # only when a file did not use the same name
            out['tables'].append(mapping_table)
        source = {'batch': plugin['id'], 'params': params, 'main': main, 'files': used, 'spec': spec, 'lang': lang}
        out['source'], out['lineage'] = source, self.lineage_of(source)
        out['dataset'] = self._register(tidy(frame.copy()), tr(f'{title} · batch of {len(rows)} files',
                                                               f'{title} · serie di {len(rows)} file'),
                                        source, {}, references=out['references'])
        # Plotted: the first number of the summary against the file number, with its error when it has one.
        first = next((c for c in frame.columns[2:] if not str(c).startswith('σ(')
                      and pd.api.types.is_numeric_dtype(frame[c])), None)
        if first is not None:
            err = f'σ({first})' if f'σ({first})' in frame.columns else None
            out['plot'] = {'kind': 'errorbar' if err else 'scatter', 'x': '#', 'y': [first], 'yerr': err,
                           'style': {'marker': 'o'}}
        else:
            out['plot'] = {}
        return out

    def _batch_dataset(self, f):
        """A file of a batch: loaded, or rebuilt from its source (after a restart, in a project); a file never
        opened (one of a folder) is read only for the batch. Second item: the id of a data set made only for the
        batch, to drop after it."""
        if f.get('dataset_id'):
            try:
                return self.dataset(f.get('dataset_id')), None
            except ApiError:
                if not f.get('source'):
                    raise
            return self.dataset(self.reopen(f['source'])['dataset_id']), None
        if not f.get('source'):
            raise ApiError('Unknown data source.', 400)
        did = self.reopen(f['source'])['dataset_id']
        return self.dataset(did), did

    def plugin_action(self, action, body):
        from ..plugins import PluginError
        pm = self.plugin_manager()
        try:
            if action == 'read':
                return pm.read(body.get('file'), body.get('id'))
            if action == 'save':
                code = str(body.get('code') or '')
                if len(code) > 2_000_000:
                    raise PluginError('The plugin file is too large.')
                return pm.save(body.get('file'), code)
            if action == 'new':
                return pm.create(body.get('name'))
            if action == 'customize':
                return pm.customize(str(body.get('id')))
            if action == 'integration':          # the first analysis using one of the user's modules
                rec = self.modules.user.get(canonical(str(body.get('name') or '')))
                if not rec:
                    raise PluginError('Not one of your modules.')
                return pm.create_integration(rec['pip'], (rec.get('imports') or [''])[0])
            if action == 'disable':
                return pm.disable(body.get('file'))
            if action == 'folder':
                return pm.open_folder()
            if action == 'reload':
                pm.reload()
                return self.analyses()
        except (PluginError, OSError) as exc:
            raise ApiError(str(exc), 422, 'plugin')
        raise ApiError('Unknown plugin action.', 404)
