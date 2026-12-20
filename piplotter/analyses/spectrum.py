"""Power spectral density (Welch or periodogram, scipy.signal) and dominant frequencies."""
import numpy as np
import pandas as pd

PLUGIN = {
    'id': 'spectrum',
    'order': 20,
    'name': {'en': 'Power spectrum (FFT / Welch)', 'it': 'Spettro di potenza (FFT / Welch)'},
    'category': 'signal',
    'description': {'en': 'Frequency content of an equally spaced signal and its dominant frequencies.',
                    'it': 'Contenuto in frequenza di un segnale equispaziato e frequenze dominanti.'},
    'suits': [                                          # figures it suits (piplotter/advisor.py)
        {'signal': 'time', 'score': 56,
         'reason': {'en': 'Frequencies in the signal (power spectrum).',
                    'it': 'Frequenze nel segnale (spettro di potenza).'}},
    ],
    'requires': ['scipy'],
    'params': [
        {'id': 'y', 'type': 'column', 'default': 'y', 'label': {'en': 'Signal', 'it': 'Segnale'}},
        {'id': 'x', 'type': 'column', 'optional': True, 'default': 'x',
         'label': {'en': 'Time column (optional)', 'it': 'Colonna del tempo (facoltativa)'}},
        {'id': 'fs', 'type': 'float', 'optional': True, 'min': 0,
         'label': {'en': 'Sampling frequency (if no time column)', 'it': 'Frequenza di campionamento (senza colonna del tempo)'}},
        {'id': 'method', 'type': 'choice', 'default': 'welch', 'label': {'en': 'Method', 'it': 'Metodo'},
         'choices': [{'value': 'welch', 'label': 'Welch'}, {'value': 'periodogram', 'label': 'periodogram'}]},
        {'id': 'detrend', 'type': 'choice', 'default': 'constant', 'label': {'en': 'Detrend', 'it': 'Rimuovi trend'},
         'choices': [{'value': 'constant', 'label': {'en': 'mean', 'it': 'media'}},
                     {'value': 'linear', 'label': {'en': 'linear', 'it': 'lineare'}}]},
        {'id': 'uneven', 'type': 'choice', 'default': 'auto',
         'label': {'en': 'Unevenly spaced times', 'it': 'Tempi non equispaziati'},
         'help': {'en': 'FFT and Welch need evenly spaced points. Automatic: small jitter is resampled on the usual '
                        'step (and said); gaps stop the analysis with where they are. Lomb–Scargle works on the times '
                        'as they are.',
                  'it': 'FFT e Welch richiedono punti equispaziati. Automatico: piccole irregolarità sono ricampionate '
                        'sul passo usuale (e lo si dice); i buchi fermano l’analisi dicendo dove sono. Lomb–Scargle '
                        'lavora sui tempi così come sono.'},
         'choices': [{'value': 'auto', 'label': {'en': 'automatic (stop at gaps)', 'it': 'automatico (fermati ai buchi)'}},
                     {'value': 'resample', 'label': {'en': 'resample on the usual step (interpolate gaps)',
                                                     'it': 'ricampiona sul passo usuale (interpola i buchi)'}},
                     {'value': 'lombscargle', 'label': {'en': 'Lomb–Scargle periodogram (uneven times)',
                                                        'it': 'periodogramma di Lomb–Scargle (tempi irregolari)'}}]},
    ],
    'references': [
        'Welch, P. The use of fast Fourier transform for the estimation of power spectra. IEEE Trans. Audio '
        'Electroacoust. 15, 70–73 (1967). doi:10.1109/TAU.1967.1161901',
        'Virtanen, P. et al. SciPy 1.0. Nature Methods 17, 261–272 (2020). doi:10.1038/s41592-019-0686-2',
    ],
}

LOMB_MAX_POINTS = 200_000
LOMB_REF = ('Scargle, J. D. Studies in astronomical time series analysis. II. Statistical aspects of spectral analysis '
            'of unevenly spaced data. Astrophys. J. 263, 835–853 (1982). doi:10.1086/160554')


def run(df, p, ctx):
    from scipy import signal
    from piplotter import signals
    # Time and signal are taken in pairs: a row with no signal value leaves out its time as well, so the step between
    # the readings left is the true one (two readings apart where one is missing), not the step of the time column.
    if p['x']:
        t, y = ctx.xy(df, p['x'], p['y'])
        unit = f'1/{p["x"]}'
    else:                                           # the row number is the clock: a missing reading is a gap
        t, y = ctx.xy(df, None, p['y'])
        if p['fs']:
            t, unit = t / float(p['fs']), 'Hz'
        else:
            unit = ctx.tr('cycles/point', 'cicli/punto')
    rows = len(df)
    t, y, info = signals.sampling(t, y)
    info['dropped'] += rows - (t.size + info['merged'] + info['dropped'])       # rows ctx.xy left out (no value)
    if t.size < 4:
        raise ValueError(ctx.tr('At least four readings with a time are needed.',
                                'Servono almeno quattro letture con un tempo.'))
    dt = info['step']
    if not dt or dt <= 0:
        raise ValueError(ctx.tr('The times do not increase.', 'I tempi non aumentano.'))
    r = ctx.result()
    tname = p['x'] or ctx.tr('row', 'riga')
    if info['dropped']:
        even = ctx.tr(f' The readings left are evenly spaced at {dt:.6g}: sampling frequency {1 / dt:.6g} {unit}.',
                      f' Le letture rimaste sono equispaziate di {dt:.6g}: frequenza di campionamento {1 / dt:.6g} {unit}.') \
            if info['regular'] and dt else ''
        r.text(ctx.tr(f'{info["dropped"]:,} of {rows:,} readings are missing (no signal value or no time) and are left '
                      'out with their times.',
                      f'{info["dropped"]:,} letture su {rows:,} mancano (senza valore del segnale o tempo) e sono '
                      'escluse con i loro tempi.') + even)
    if info['reordered']:
        r.text(ctx.tr(f'The rows were not in order of {tname}: they are taken in increasing {tname}.',
                      f'Le righe non erano in ordine di {tname}: sono prese per {tname} crescente.'))
    if info['merged']:
        r.text(ctx.tr(f'{info["merged"]:,} repeated times: the readings at the same time are averaged.',
                      f'{info["merged"]:,} tempi ripetuti: le letture allo stesso tempo sono mediate.'))
    method = p['method']
    if not info['regular']:
        evidence = ctx.tr(f'the steps of {tname} are not even (usual step {dt:.6g}, largest {info["largest"]:.6g} '
                          f'after {tname} = {info["first_gap"]:.6g}; {info["gaps"]} gaps over 1.5 steps)',
                          f'i passi di {tname} non sono costanti (passo usuale {dt:.6g}, il più lungo {info["largest"]:.6g} '
                          f'dopo {tname} = {info["first_gap"]:.6g}; {info["gaps"]} buchi oltre 1,5 passi)')
        if p['uneven'] == 'lombscargle':
            method = 'lombscargle'
            r.text(ctx.tr(f'Uneven times ({evidence}): Lomb–Scargle periodogram on the times as they are.',
                          f'Tempi irregolari ({evidence}): periodogramma di Lomb–Scargle sui tempi così come sono.'))
        elif p['uneven'] == 'resample' or (p['uneven'] == 'auto' and not info['gaps']):
            grid_t = t[0] + dt * np.arange(int(round((t[-1] - t[0]) / dt)) + 1)
            r.text(ctx.tr(f'{evidence[0].upper()}{evidence[1:]}: the signal is linearly resampled on the usual step '
                          f'({grid_t.size:,} points) before the spectrum.',
                          f'{evidence[0].upper()}{evidence[1:]}: il segnale è ricampionato linearmente sul passo usuale '
                          f'({grid_t.size:,} punti) prima dello spettro.'))
            t, y = grid_t, np.interp(grid_t, t, y)
        else:
            raise ValueError(ctx.tr(f'FFT and Welch need evenly spaced readings, but {evidence}. Look at the time '
                                    'column; then choose “Unevenly spaced times”: resample on the usual step '
                                    '(interpolates across the gaps) or Lomb–Scargle (uses the times as they are).',
                                    f'FFT e Welch richiedono letture equispaziate, ma {evidence}. Controlla la colonna '
                                    'del tempo; poi scegli «Tempi non equispaziati»: ricampiona sul passo usuale '
                                    '(interpola attraverso i buchi) o Lomb–Scargle (usa i tempi così come sono).'))
    fs = 1 / dt
    if method == 'lombscargle':
        # Lomb–Scargle costs readings × frequencies: kept to about 5·10⁷ operations (seconds), since a project
        # computes its analyses again when it opens. Longer signals are best resampled.
        if y.size > LOMB_MAX_POINTS:
            raise ValueError(ctx.tr(f'Lomb–Scargle on {y.size:,} readings would take too long (at most '
                                    f'{LOMB_MAX_POINTS:,}): resample on the usual step instead.',
                                    f'Lomb–Scargle su {y.size:,} letture richiederebbe troppo tempo (al massimo '
                                    f'{LOMB_MAX_POINTS:,}): ricampiona invece sul passo usuale.'))
        span = t[-1] - t[0]
        n_f = int(5 * span * fs / 2)                                        # 5× oversampled, up to the usual Nyquist
        most = max(2000, int(5e7 / y.size))
        f = np.arange(1, n_f + 1) / (5 * span) if n_f <= most else np.linspace(1 / (5 * span), fs / 2, most)
        if n_f > most:
            r.text(ctx.tr(f'Lomb–Scargle on {most:,} frequencies (of {n_f:,}) to keep it quick: resolution '
                          f'{f[1] - f[0]:.3g} {unit}.',
                          f'Lomb–Scargle su {most:,} frequenze (di {n_f:,}) per restare rapido: risoluzione '
                          f'{f[1] - f[0]:.3g} {unit}.'))
        yd = signal.detrend(y, type=p['detrend']) if p['detrend'] == 'linear' else y - y.mean()
        pxx = signal.lombscargle(t, yd, 2 * np.pi * f)
        r.cite(LOMB_REF)
        power = ctx.tr('power', 'potenza')
    else:
        if method == 'welch':
            f, pxx = signal.welch(y, fs=fs, nperseg=min(y.size, max(256, y.size // 8)), detrend=p['detrend'])
        else:
            f, pxx = signal.periodogram(y, fs=fs, detrend=p['detrend'])
        power = 'PSD'
    keep = f > 0
    f, pxx = f[keep], pxx[keep]
    peaks, _ = signal.find_peaks(pxx)
    top = peaks[np.argsort(pxx[peaks])[::-1][:5]] if peaks.size else np.array([int(np.argmax(pxx))])
    r.value(ctx.tr('sampling frequency', 'frequenza di campionamento'), fs, None, unit, key='fs')
    r.value(ctx.tr('readings used', 'letture usate'), int(y.size), key='n')
    r.value(ctx.tr('frequency resolution', 'risoluzione in frequenza'), float(f[1] - f[0]) if f.size > 1 else None, None, unit)
    r.value(ctx.tr('dominant frequency', 'frequenza dominante'), float(f[top[0]]), None, unit, key='f_peak')
    r.table(ctx.tr('Dominant frequencies', 'Frequenze dominanti'),
            [{ctx.tr('frequency', 'frequenza'): f[i], ctx.tr('period', 'periodo'): 1 / f[i], power: pxx[i]} for i in top])
    data = pd.DataFrame({ctx.tr('frequency', 'frequenza'): f, power: pxx})
    r.data(data, name=f'{power} · {p["y"]}', plot={'kind': 'line', 'x': data.columns[0], 'y': [power],
                                                  'axes': {'yscale': 'log'},
                                                  'text': {'xlabel': f'{data.columns[0]} ({unit})'}})
    return r
