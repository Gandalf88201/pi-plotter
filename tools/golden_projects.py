"""Reference arrays of the projects in tests/golden/projects, and how far today's π-plotter is from them.

    python tools/golden_projects.py dump  CHECKOUT VERSION   # with the code of CHECKOUT (e.g. an export of tag v0.2.3):
                                                             # reopen saved-by-VERSION.piplot and write every data set
                                                             # it makes, at full precision, to saved-by-VERSION/*.csv
    python tools/golden_projects.py compare [VERSION …]      # with this checkout: reopen each project and compare
                                                             # every data set with those arrays, value by value

A checksum of a table only says whether it changed; the comparison says where and by how much (columns added or gone,
rows, missing entries, the largest absolute and relative deviation of each column), which is what the 0.2.12
validation plan (B3) asks for. tests/test_sources.py runs the comparison with its tolerances.
Run it with the Python of the service (.venv/bin/python), which has NumPy, pandas, SciPy and Matplotlib.
"""
import io
import json
from pathlib import Path
import re
import sys
import tempfile

GOLDEN = Path(__file__).resolve().parent.parent / 'tests' / 'golden' / 'projects'


def safe(name):
    return re.sub(r'[^0-9A-Za-z_.-]+', '_', str(name)).strip('_') or 'data'


def reopen_all(app_root, blob):
    """{name: DataFrame} of every data set the project makes (its files by name, its views by id), with the code
    found under app_root."""
    sys.path.insert(0, str(app_root))
    from piplotter.modules import ModuleManager
    from piplotter.server import App
    with tempfile.TemporaryDirectory() as folder:
        mods = ModuleManager(state_dir=folder, online=False) if 'state_dir' in ModuleManager.__init__.__code__.co_varnames \
            else ModuleManager()
        mods.require = lambda ids: None
        app = App('t', Path(folder), mods, 10 ** 9)
        p = app.open_project('old.piplot', io.BytesIO(blob), len(blob))['project']
        found = {f['name']: f['source'] for f in p['files']}
        found.update({v['id']: v['dataset']['source'] for v in p['views']})
        out = {}
        for name, source in found.items():
            ds = app.dataset(app.reopen(source)['dataset_id'])
            df = ds['df'].copy()
            df.attrs['masked'] = sorted(int(r) for r in ds['df'].attrs.get('masked', []))
            out[name] = df
        return out


def dump(checkout, version):
    blob = (GOLDEN / f'saved-by-{version}.piplot').read_bytes()
    target = GOLDEN / f'saved-by-{version}'
    target.mkdir(exist_ok=True)
    index = {}
    for name, df in reopen_all(Path(checkout), blob).items():
        file = f'{safe(name)}.csv'
        df.to_csv(target / file, index=False, float_format='%.17g')
        index[name] = {'file': file, 'masked': df.attrs['masked']}
    (target / 'index.json').write_text(json.dumps(index, indent=1, ensure_ascii=False), encoding='utf-8')
    print(f'{len(index)} data sets written to {target}')


RTOL, ATOL = 1e-9, 1e-12          # a number matches when |today − reference| ≤ ATOL + RTOL·|reference|


def differences(ref, got, rtol=RTOL, atol=ATOL):
    """What changed between a reference table and today's: {'added', 'gone', 'rows', 'columns': {name: {'missing'
    (entries missing in one and not the other), 'abs', 'rel' (largest deviations; rel against max(|reference|, atol),
    so a cell that is 0 in the reference and 1e-16 today is not a huge relative change), 'within' (every number within
    atol + rtol·|reference|), 'text' (text cells that differ)}}}."""
    import numpy as np
    import pandas as pd
    out = {'added': [c for c in got.columns if c not in ref.columns],
           'gone': [c for c in ref.columns if c not in got.columns], 'rows': (len(ref), len(got)), 'columns': {}}
    if len(ref) != len(got):
        return out
    for c in ref.columns:
        if c not in got.columns:
            continue
        a, b = ref[c], got[c]
        na, nb = pd.to_numeric(a, errors='coerce'), pd.to_numeric(b, errors='coerce')
        numeric = (na.notna() | a.isna()).all() and (nb.notna() | b.isna()).all()
        if numeric:
            x, y = na.to_numpy(float), nb.to_numpy(float)
            miss = int(np.sum(np.isnan(x) != np.isnan(y)))
            both = ~np.isnan(x) & ~np.isnan(y)
            d = np.abs(x[both] - y[both])
            rel = d / np.maximum(np.abs(x[both]), atol)
            out['columns'][str(c)] = {'missing': miss, 'abs': float(d.max()) if d.size else 0.0,
                                      'rel': float(rel[d > 0].max()) if np.any(d > 0) else 0.0,
                                      'within': bool(np.all(d <= atol + rtol * np.abs(x[both]))), 'text': 0}
        else:
            text = int(np.sum(a.astype(str).to_numpy() != b.astype(str).to_numpy()))
            out['columns'][str(c)] = {'missing': 0, 'abs': 0.0, 'rel': 0.0, 'within': True, 'text': text}
    return out


def load_reference(version):
    import pandas as pd
    target = GOLDEN / f'saved-by-{version}'
    index = json.loads((target / 'index.json').read_text(encoding='utf-8'))
    return {name: (pd.read_csv(target / e['file']), e['masked']) for name, e in index.items()}


def compare(versions):
    import pandas as pd
    root = Path(__file__).resolve().parent.parent
    for version in versions:
        blob = (GOLDEN / f'saved-by-{version}.piplot').read_bytes()
        ref = load_reference(version)
        now = reopen_all(root, blob)
        print(f'== saved by {version.replace("_", ".")}')
        for name, (table, masked) in ref.items():
            got = now.get(name)
            if got is None:
                print(f'  {name}: not made any more')
                continue
            got = pd.read_csv(io.StringIO(got.to_csv(index=False, float_format='%.17g')))   # as the reference was read
            d = differences(table, got)
            worst = max(((c, v) for c, v in d['columns'].items()), key=lambda cv: cv[1]['rel'], default=(None, None))
            flag = '' if not (d['added'] or d['gone'] or d['rows'][0] != d['rows'][1] or (worst[1] and (
                worst[1]['rel'] or worst[1]['missing'] or worst[1]['text']))) else '  ←'
            print(f'  {name}: rows {d["rows"][0]}→{d["rows"][1]}, added {d["added"] or "—"}, gone {d["gone"] or "—"}, '
                  f'largest rel. deviation {worst[1]["rel"] if worst[1] else 0:.3g} ({worst[0] or "—"})'
                  f'{", masked rows differ" if masked != sorted(now[name].attrs.get("masked", [])) else ""}{flag}')


if __name__ == '__main__':
    if len(sys.argv) >= 4 and sys.argv[1] == 'dump':
        dump(sys.argv[2], sys.argv[3])
    elif len(sys.argv) >= 2 and sys.argv[1] == 'compare':
        compare(sys.argv[2:] or ['0_2_3', '0_2_4'])
    else:
        print(__doc__)
