# π-plotter 0.2.13

**Fixes from the enhancement and validation plan of 20 December 2026: correlation figures, spectra with missing
readings, kinetics with an exact law, areas of histograms, the meaning of the Y error in fits, batch columns, Cox
regression, 3D previews, and old projects compared value by value.**
*Italiano più sotto.*

## What's fixed

- **Correlation matrix drawn with the coefficient chosen.** The figure of *Correlation* recomputed Pearson's r whatever
  was chosen: with x = 1…10 and y = 1…9 then 1000, Spearman and Kendall were 1 in the table and 0.53 in the figure. The
  figure (and the interactive HTML) now draws the coefficient of the analysis, names it on the colour bar, keeps it in
  the project, and offers it as *Coefficient* among the options of any correlation matrix. Pairs with fewer than 3
  values in common are left empty (—) instead of 0.
- **Power spectrum with missing readings.** Time and signal were filtered apart, so a signal with every other reading
  missing kept a 0.01 s step instead of 0.02 s and gave 10 Hz for a 5 Hz sine. They are now kept in pairs: the result
  says how many readings are missing and the sampling frequency of those left (50 Hz there, and 5 Hz found). Rows out of
  order are sorted and repeated times averaged, both said; uneven times stop the analysis with where the gaps are, and a
  new choice *Unevenly spaced times* resamples on the usual step or computes the Lomb–Scargle periodogram.
- **Reaction kinetics with an exact law.** For C = 20 − 2t the zero-order fit has no residual, so no finite AIC, and
  the recipe chose first order with a half-life of 24 615. An exact fit is now recognised and chosen (fewest parameters
  first; others as simple and exact reported as ties): zero order, k = 2, t½ = 5, also with the clock started at 100.
  An AIC of 0 is a score, no longer taken as missing.
- **Area of a histogram.** *Integral & area* on a histogram joined the bin centres and left out half of each end bin:
  a density histogram of ten bins gave 0.90. The area is now Σ height × width of the bins (a bin cut by the range counts
  for its part inside), 1 for a density, with the number of values in the range. On a curve, a limit between two points
  is interpolated: y = 1 from 0.5 to 4.5 gives 4, not 3.
- **What the Y error means in a fit.** *Curve fitting* treated σ as the absolute uncertainty, *Global fit* as relative
  weights, so one curve gave a slope error of 0.110 in one and 0.0087 in the other. Both now offer the same choice —
  *absolute σ*, *relative weights*, *no weights* —, say it in the report and show the residual variance apart. With the
  same choice they agree. Defaults keep each tool's numbers: absolute in *Curve fitting*; *absolute* for a new global
  fit, while projects saved before keep the relative weights they had.
- **An unused error column no longer removes points.** With weights off, a row with a missing Y error was still left
  out of a global fit (9 points of 10). The weighting is now decided first: unweighted fits keep every x-y pair;
  weighted fits leave out the rows with a missing, zero or negative σ and say how many.
- **Batch: never the wrong sample.** When a file had no column for the chosen Y (sample2), the batch used its first Y
  (sample1) and gave a plausible fit of the wrong sample. Such a file is now left out with the reason. Before running,
  the files where a column of another name would be used are shown for confirmation; a file that draws a column of the
  same name uses it, whatever its order; *Columns used in each file* says which column was used where.
- **Batch of peak fits: every peak.** A new table *One row per peak* keeps centre, height, FWHM, area, area %, their
  errors, shape and baseline of every peak of every file (peaks numbered within each file).
- **Cox regression** built its null model with no columns, which fails with NumPy 2.3 and statsmodels ≥ 0.14.6. The
  likelihood-ratio test now uses the model's own likelihood with every coefficient at 0 (same subjects, censoring and
  ties), checked against an independent Efron computation.
- **3D figures.** The rotating preview called a part of Matplotlib that 3.10 does not have; it now uses public calls,
  and if the preview cannot be made the static image stays. Static 3D surfaces need Matplotlib 3.10 or later: the
  declared minimum is now **3.10** (was 3.8, which could not draw them).
- **Old projects compared value by value.** The projects saved by 0.2.3 and 0.2.4 are now checked against the arrays
  those versions made, not checksums: every table is equal (largest relative deviation 0 on this machine), except the
  batch of noise-free curves, which now reports its residual variance and no AIC/BIC for its exact fits (see above).
  `tools/golden_projects.py compare` prints the deviations. Numbers must agree within 10⁻¹² + 10⁻⁹·|x|, so last-digit
  differences of another platform pass and real changes do not.
- **Checked with the audit's library versions** (NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, Matplotlib 3.10.8,
  statsmodels 0.14.6; macOS): 0.2.12 shows the audit's 8 errors (Cox, 3D previews), this version passes every test and
  every old table. The audit's 10 checksum differences of old projects did not occur on macOS: they come from its Linux
  platform, and the new comparison is the check to run there. Clean installs on Windows and Linux remain to be tested.
- **Lomb–Scargle** is limited to 200 000 readings, and its frequencies to keep the computation to seconds (said in the
  result), since projects compute their analyses again when they open.
- **Tests.** `tests/test_validation_plan.py` holds every case of the plan with its reference numbers.
- **Version 0.2.13.** Projects keep the same format (version 1): those of 0.2.12 and earlier open as they are. Those
  saved by 0.2.13 open in 0.2.12, which computes their analyses its own way (for example a global fit with absolute σ
  there takes relative weights).

## Italiano

**Correzioni dal piano di miglioramento e validazione del 20 dicembre 2026: grafici di correlazione, spettri con letture
mancanti, cinetica con una legge esatta, aree di istogrammi, il significato dell’errore Y nei fit, colonne in serie,
regressione di Cox, anteprime 3D e vecchi progetti confrontati valore per valore.**

- **Matrice di correlazione disegnata con il coefficiente scelto.** Il grafico della *Correlazione* ricalcolava la r di
  Pearson qualunque fosse la scelta: con x = 1…10 e y = 1…9 poi 1000, Spearman e Kendall valevano 1 nella tabella e 0,53
  nel grafico. Ora il grafico (e l’HTML interattivo) disegna il coefficiente dell’analisi, lo indica sulla barra dei
  colori, lo conserva nel progetto e lo offre come *Coefficiente* tra le opzioni di ogni matrice di correlazione. Le
  coppie con meno di 3 valori in comune restano vuote (—) invece di 0.
- **Spettro di potenza con letture mancanti.** Tempo e segnale erano filtrati separatamente, così un segnale con una
  lettura su due mancante teneva un passo di 0,01 s invece di 0,02 s e dava 10 Hz per un seno a 5 Hz. Ora restano in
  coppia: il risultato dice quante letture mancano e la frequenza di campionamento di quelle rimaste (lì 50 Hz, e 5 Hz
  trovati). Righe fuori ordine vengono ordinate e tempi ripetuti mediati, dicendolo; tempi irregolari fermano l’analisi
  indicando i buchi, e una nuova scelta *Tempi non equispaziati* ricampiona sul passo usuale o calcola il periodogramma
  di Lomb–Scargle.
- **Cinetica di reazione con una legge esatta.** Per C = 20 − 2t il fit di ordine zero non ha residui, quindi nessun AIC
  finito, e la ricetta sceglieva il primo ordine con un tempo di dimezzamento di 24 615. Ora un fit esatto è riconosciuto
  e scelto (prima quello con meno parametri; altri altrettanto semplici ed esatti indicati come pari): ordine zero,
  k = 2, t½ = 5, anche con l’orologio partito da 100. Un AIC di 0 è un valore, non più preso per mancante.
- **Area di un istogramma.** *Integrale e area* su un istogramma univa i centri degli intervalli e lasciava fuori metà di
  ogni intervallo estremo: un istogramma di densità di dieci intervalli dava 0,90. Ora l’area è Σ altezza × larghezza
  degli intervalli (uno tagliato dall’intervallo conta per la parte interna), 1 per una densità, con il numero di valori
  nell’intervallo. Su una curva un limite tra due punti è interpolato: y = 1 da 0,5 a 4,5 dà 4, non 3.
- **Che cosa significa l’errore Y in un fit.** Il *Fit di curve* trattava σ come incertezza assoluta, il *Fit globale*
  come pesi relativi, così una curva dava un errore sulla pendenza di 0,110 nell’uno e 0,0087 nell’altro. Ora entrambi
  offrono la stessa scelta — *σ assoluto*, *pesi relativi*, *nessun peso* —, la dicono nel riepilogo e mostrano a parte
  la varianza dei residui. Con la stessa scelta coincidono. I valori predefiniti mantengono i numeri di ciascuno:
  assoluto nel *Fit di curve*; *assoluto* per un nuovo fit globale, mentre i progetti salvati prima mantengono i pesi
  relativi che avevano.
- **Una colonna di errore non usata non toglie più punti.** Senza pesi, una riga con errore Y mancante era comunque
  esclusa dal fit globale (9 punti su 10). Ora la pesatura è decisa prima: i fit non pesati tengono ogni coppia x-y; quelli
  pesati escludono le righe con σ mancante, nullo o negativo e dicono quante.
- **In serie: mai il campione sbagliato.** Quando un file non aveva una colonna per la Y scelta (sample2), la serie usava
  la sua prima Y (sample1) e dava un fit plausibile del campione sbagliato. Ora quel file è escluso con il motivo. Prima di
  eseguire vengono mostrati, da confermare, i file in cui verrebbe usata una colonna con un altro nome; un file che disegna
  una colonna con lo stesso nome usa quella, in qualunque ordine; *Colonne usate in ogni file* dice quale colonna è stata
  usata dove.
- **Fit dei picchi in serie: ogni picco.** Una nuova tabella *Una riga per picco* conserva centro, altezza, FWHM, area,
  area %, i loro errori, forma e linea di base di ogni picco di ogni file (picchi numerati in ogni file).
- **Regressione di Cox:** costruiva il modello nullo senza colonne, che fallisce con NumPy 2.3 e statsmodels ≥ 0.14.6.
  Il test del rapporto di verosimiglianza usa ora la verosimiglianza del modello stesso con tutti i coefficienti a 0
  (stessi soggetti, censure e pareggi), verificata con un calcolo di Efron indipendente.
- **Figure 3D.** L’anteprima rotante chiamava una parte di Matplotlib che la 3.10 non ha; ora usa chiamate pubbliche, e
  se l’anteprima non si può fare resta l’immagine statica. Le superfici 3D statiche richiedono Matplotlib 3.10 o
  successivo: il minimo dichiarato è ora **3.10** (era 3.8, che non poteva disegnarle).
- **Vecchi progetti confrontati valore per valore.** I progetti salvati dalla 0.2.3 e dalla 0.2.4 sono ora confrontati
  con le tabelle prodotte da quelle versioni, non con checksum: ogni tabella è uguale (deviazione relativa massima 0 su
  questa macchina), tranne la serie di curve senza rumore, che ora riporta la varianza dei residui e nessun AIC/BIC per i
  suoi fit esatti (vedi sopra). `tools/golden_projects.py compare` stampa le deviazioni. I numeri devono coincidere
  entro 10⁻¹² + 10⁻⁹·|x|, così le differenze nell’ultima cifra di un’altra piattaforma passano e i cambiamenti veri no.
- **Verificata con le versioni delle librerie della revisione** (NumPy 2.3.5, pandas 2.2.3, SciPy 1.17.0, Matplotlib
  3.10.8, statsmodels 0.14.6; macOS): la 0.2.12 mostra gli 8 errori della revisione (Cox, anteprime 3D), questa versione
  supera ogni test e ogni vecchia tabella. Le 10 differenze di checksum dei vecchi progetti non si sono verificate su
  macOS: vengono dalla piattaforma Linux della revisione, e il nuovo confronto è il controllo da eseguire lì. Restano da
  provare installazioni pulite su Windows e Linux.
- **Lomb–Scargle** è limitato a 200 000 letture, e le sue frequenze in modo che il calcolo resti di pochi secondi (lo
  dice il risultato), perché i progetti ricalcolano le loro analisi quando si aprono.
- **Test.** `tests/test_validation_plan.py` contiene ogni caso del piano con i suoi numeri di riferimento.
- **Versione 0.2.13.** I progetti mantengono lo stesso formato (versione 1): quelli della 0.2.12 e precedenti si aprono
  così come sono. Quelli salvati dalla 0.2.13 si aprono nella 0.2.12, che ne calcola le analisi a modo suo (per esempio
  un fit globale con σ assoluto vi prende pesi relativi).

# π-plotter 0.2.12

**Fixes: script export, confidence bands, text encoding, density curves, the table editor; sturdier formulas, plugins and server.**
*Italiano più sotto.*

## What's fixed

- **Python script export of contour, 3D surface, matrix heat maps and long lines.** The `.zip` shipped the renderer
  without two of the modules it uses, so `python make_figure.py` stopped with "attempted relative import" for contour and
  3D surface plots, heat maps of a matrix table and lines of more than 100 000 points. The bundle now carries them.
- **Confidence band of a fit when a parameter is at or near 0.** The band is computed by numerical derivatives; their
  step was proportional to the parameter's value, so a parameter at 0 (an intercept, a baseline held at 0) got a step too
  small to change the curve and its uncertainty dropped out of the band. The step now follows the parameter's standard
  error when its value is near 0. Bands of other fits are unchanged.
- **UTF-8 text files over 256 KB read as cp1252.** The format is detected on the first 256 KB; when that sample ended in
  the middle of a character (°, µ, accented letters), UTF-8 was rejected and the whole file read as cp1252: "°C" became
  "Â°C". The sample now ends at a line break.
- **Density curve (KDE) of a constant group.** A group whose values were all equal, or spanned less than about two
  bandwidths, stopped the figure with "x and y must have same first dimension". Its curve is now drawn: a narrow peak at
  that value.
- **Memory limit with many copies of one result.** Copies of an analysis made again for the same source share one
  table, but each counted toward the 2 GB kept in memory: 30 copies of a 100 MB result counted 3 GB and pushed out tables
  still in use, which then had to be made again. Shared tables now count once.
- **Table editor with many rows.** **＋ Row** stopped working after selecting more than about 100 000 rows, and pages
  with many excluded rows were slow to draw.
- **Deleting rows when many are excluded.** Deleting 1000 rows of a table with 300 000 excluded rows took about a
  minute; it now takes about a second.
- **Custom fit formulas take numbers only.** Text in a formula is refused, and a huge power such as `9**9**9` now
  fails at once instead of keeping π-plotter busy for minutes. Formulas also arrive inside shared projects, whose
  analyses run when they are opened.
- **Plugins work on a table of their own.** Adding, dropping or renaming columns of `df` inside a plugin no longer
  changes the figure's data (see PLUGINS.md).
- **Global fit uncertainties** are computed from the SVD of the Jacobian, as *Curve fitting* does: the same numbers
  when the fit is well determined, more accurate when parameters are strongly correlated.
- **Small things.** The value reader under the mouse updates once per frame; the local server refuses a malformed
  request size at once and never reads a refused upload as the next request.
- **Version 0.2.12.** Projects keep the same format (version 1): those of 0.2.11 and earlier open as they are, and
  those saved by 0.2.12 open in 0.2.11.

## Italiano

**Correzioni: esportazione dello script, bande di confidenza, codifica del testo, curve di densità, l'editor della tabella; formule, plugin e server più solidi.**

- **Esportazione come script Python di contour, superfici 3D, mappe di calore di matrici e linee lunghe.** Lo `.zip`
  conteneva il programma di disegno senza due dei moduli che usa, così `python make_figure.py` si fermava con «attempted
  relative import» per i grafici contour e le superfici 3D, le mappe di calore di una tabella a matrice e le linee di più
  di 100 000 punti. Ora il pacchetto li contiene.
- **Banda di confidenza di un fit quando un parametro è a 0 o vicino a 0.** La banda è calcolata con derivate numeriche;
  il loro passo era proporzionale al valore del parametro, così un parametro a 0 (un'intercetta, una linea di base tenuta
  a 0) aveva un passo troppo piccolo per cambiare la curva e la sua incertezza spariva dalla banda. Ora il passo segue
  l'errore standard del parametro quando il suo valore è vicino a 0. Le bande degli altri fit non cambiano.
- **File di testo UTF-8 oltre 256 KB letti come cp1252.** Il formato è riconosciuto sui primi 256 KB; quando quel campione
  finiva a metà di un carattere (°, µ, lettere accentate), UTF-8 era scartato e l'intero file letto come cp1252: «°C»
  diventava «Â°C». Ora il campione finisce a un a capo.
- **Curva di densità (KDE) di un gruppo costante.** Un gruppo con tutti i valori uguali, o distribuiti su meno di circa
  due larghezze di banda, fermava la figura con «x and y must have same first dimension». Ora la sua curva è disegnata:
  un picco stretto su quel valore.
- **Limite di memoria con molte copie di un risultato.** Le copie di un'analisi rifatta per la stessa sorgente
  condividono una tabella, ma ognuna contava nei 2 GB tenuti in memoria: 30 copie di un risultato da 100 MB contavano
  3 GB e facevano uscire tabelle ancora in uso, che poi andavano rifatte. Ora le tabelle condivise contano una volta.
- **Editor della tabella con molte righe.** **＋ Riga** smetteva di funzionare dopo aver selezionato più di circa
  100 000 righe, e le pagine con molte righe escluse erano lente da disegnare.
- **Eliminare righe quando molte sono escluse.** Eliminare 1000 righe di una tabella con 300 000 righe escluse
  richiedeva circa un minuto; ora circa un secondo.
- **Le formule di fit personalizzate accettano solo numeri.** Il testo in una formula è rifiutato, e una potenza
  enorme come `9**9**9` ora fallisce subito invece di tenere occupato π-plotter per minuti. Le formule arrivano anche
  dentro progetti condivisi, le cui analisi si eseguono all'apertura.
- **I plugin lavorano su una tabella tutta loro.** Aggiungere, togliere o rinominare colonne di `df` in un plugin non
  cambia più i dati del grafico (vedi PLUGINS.md).
- **Le incertezze del fit globale** sono calcolate dalla SVD dello jacobiano, come fa *Fit di curve*: gli stessi
  numeri quando il fit è ben determinato, più accurati quando i parametri sono fortemente correlati.
- **Piccole cose.** Il lettore dei valori sotto il mouse si aggiorna una volta per fotogramma; il server locale
  rifiuta subito una dimensione della richiesta malformata e non legge mai un caricamento rifiutato come la richiesta
  successiva.
- **Versione 0.2.12.** I progetti mantengono lo stesso formato (versione 1): quelli della 0.2.11 e precedenti si aprono
  così come sono, e quelli salvati dalla 0.2.12 si aprono nella 0.2.11.

---

# π-plotter 0.2.11

**IR spectra of gases, and crowded peak labels.**
*Italiano più sotto.*

## What's new

- **IR peak assignment groups rotational lines into bands.** A gas spectrum recorded at high resolution shows each band
  as dozens of narrow rotational lines (P, Q, R branches): each was taken as a peak, so a CH₂FCl spectrum at 0.03 cm⁻¹
  gave 139 labelled "peaks" and a figure covered in leader lines. Rotational lines are now recognised (at least 20 lines
  narrower than 1 cm⁻¹) and the peaks are sought on the band contour — the spectrum smoothed to **Band resolution**
  (8 cm⁻¹ when empty; 0 lists every line) — drawn dotted on the copy; the table gives each band's range and its number
  of **lines**. On that spectrum: 8 bands (C–H, CO₂, CH₂, the C–F P/R pair, C–Cl, CO₂, the low band near 373).
- **Spikes and saturated bands.** Transmittance far above 100 % (a spike, e.g. 105 in a 0–1 spectrum) is left out and
  no longer makes the spectrum read as a percentage (which shifted the whole absorbance); transmittance ≤ 0.1 % (also
  below 0) marks the band **saturated** — absorbance capped at 3, centre and height said to be uncertain — and those
  points no longer set the range the default prominence comes from.
- **Labels that fit.** A label with no free place near its point is now **left out** instead of being moved far away
  on a long leader line (at most 40 pt from its point, never across another leader or label); the peak stays in the
  table and zooming in shows its label. Layers can carry a **budget**: *IR peak assignment* labels at most 15 peaks in
  view (**Labels in the figure, at most**), the strongest and most likely first, and *Peak finding* can do the same by
  prominence. IR labels are written **upwards** when that lets more of them fit (**Labels written**: horizontal is
  tried first). The legend is now an obstacle no label may cover. For plugins:
  `r.overlay(..., text_max=, text_rank=, text_vertical=True | 'auto')`; an empty label writes nothing.
- **Baseline on long signals.** arPLS and AsLS on more than 3000 points are fitted on about 3000 of them and drawn
  through all: with λ growing as n⁴ (5.6·10¹⁵ for 150 000 points) the solve on every point was numerically singular and
  the baseline landed several units away from the signal.
- **Version 0.2.11.** Projects keep the same format (version 1): those of 0.2.10 and earlier open as they are; layers
  saved by 0.2.11 carry three more label settings, which earlier versions ignore.

## Italiano

**Spettri IR di gas, ed etichette dei picchi affollate.**

- **L’assegnazione dei picchi IR raggruppa le righe rotazionali in bande.** Uno spettro di un gas registrato ad alta
  risoluzione mostra ogni banda come decine di righe rotazionali strette (rami P, Q, R): ognuna era presa per un picco,
  così uno spettro di CH₂FCl a 0,03 cm⁻¹ dava 139 «picchi» etichettati e una figura coperta di linee di richiamo. Ora le
  righe rotazionali sono riconosciute (almeno 20 righe più strette di 1 cm⁻¹) e i picchi sono cercati sul contorno delle
  bande — lo spettro smussato alla **Risoluzione delle bande** (8 cm⁻¹ se vuota; 0 elenca ogni riga) — disegnato
  tratteggiato sulla copia; la tabella dà l’intervallo di ogni banda e il numero delle sue **righe**. Su quello spettro:
  8 bande (C–H, CO₂, CH₂, la coppia P/R del C–F, C–Cl, CO₂, la banda bassa vicino a 373).
- **Picchi spuri e bande sature.** Una trasmittanza molto sopra il 100 % (un picco spurio, per esempio 105 in uno spettro
  0–1) è tralasciata e non fa più leggere lo spettro come percentuale (cosa che spostava tutta l’assorbanza); una
  trasmittanza ≤ 0,1 % (anche sotto 0) segna la banda come **satura** — assorbanza limitata a 3, centro e altezza
  dichiarati incerti — e quei punti non fissano più l’intervallo da cui viene la prominenza predefinita.
- **Etichette che entrano.** Un’etichetta senza posto libero vicino al suo punto ora è **tralasciata** invece di essere
  spostata lontano con una lunga linea di richiamo (al massimo a 40 pt dal suo punto, mai attraverso un’altra linea o
  etichetta); il picco resta nella tabella e ingrandendo se ne vede l’etichetta. Gli strati possono avere un
  **limite**: l’*Assegnazione dei picchi IR* etichetta al massimo 15 picchi visibili (**Etichette nella figura, al
  massimo**), prima i più intensi e probabili, e la *Ricerca dei picchi* può fare lo stesso per prominenza. Le etichette
  IR sono scritte **in verticale** quando così ne entrano di più (**Etichette scritte**: prima si prova in orizzontale).
  La legenda ora è un ostacolo che nessuna etichetta può coprire. Per i plugin:
  `r.overlay(..., text_max=, text_rank=, text_vertical=True | 'auto')`; un’etichetta vuota non scrive nulla.
- **Linea di base sui segnali lunghi.** arPLS e AsLS su più di 3000 punti sono adattati su circa 3000 di essi e tracciati
  su tutti: con λ che cresce come n⁴ (5,6·10¹⁵ per 150 000 punti) la soluzione su ogni punto era numericamente singolare
  e la linea di base finiva parecchie unità lontano dal segnale.
- **Versione 0.2.11.** I progetti mantengono lo stesso formato (versione 1): quelli della 0.2.10 e precedenti si aprono
  così come sono; gli strati salvati dalla 0.2.11 hanno tre impostazioni in più per le etichette, che le versioni
  precedenti ignorano.

---

# π-plotter 0.2.10

**Points excluded by a range: of rows, of X or of Y.**
*Italiano più sotto.*

## What's new

- **✕ Exclude a range…** in the bar of the Data table opens a dialog that asks first what the range is about:
  **row numbers** (as the table shows them), **X values** of the figure, **Y values** (one Y column, chosen when there
  are several) or a written **condition**. Rows and values are kept apart on purpose: row 3000 and X = 3000 are
  different points as soon as X does not go 1, 2, 3… or the rows are not in order of X. A range is *From* and/or *To*
  (ends included, an empty side has no limit), inside or — ticked — outside; a condition is written like a column
  formula (`col1 > 3000`, `1000 < col1 < 2000`, `col1 < 500 or col1 > 4000`, `row > 3000`). **Before anything is
  excluded** the dialog shows the condition it makes and how many rows it takes, from which row to which, and how many
  are out already (`/api/table/match`); *Exclude* stays off while no new row would go out. Excluded rows behave as
  before: grey crosses on the figure, out of every analysis, which runs again by itself; Undo brings them back.
- The edit is kept as the condition (`{'op': 'mask', 'where': 'col1 >= 3000'}`, `tables.condition_rows`), not as a
  list of rows, so *Where it comes from* and projects show what was asked. In conditions `row` is the number of the row
  as the table shows it (a column called `row` comes first); a row with an empty cell in a column of the condition is
  left as it is. A condition that matches no row, or is not a comparison, is said (an unknown name lists the columns).
- **Version 0.2.10.** Projects saved by 0.2.9 and earlier open as they are (same format, version 1); a project with
  points excluded by a range or a condition needs 0.2.10 to open.

## Italiano

**Punti esclusi per intervallo: di righe, di X o di Y.**

- **✕ Escludi un intervallo…** nella barra della Tabella dati apre una finestra che chiede prima a cosa si riferisce
  l’intervallo: **numeri di riga** (come li mostra la tabella), **valori di X** del grafico, **valori di Y** (una colonna
  Y, da scegliere quando sono più di una) o una **condizione** scritta. Righe e valori sono tenuti distinti di
  proposito: la riga 3000 e X = 3000 sono punti diversi appena la X non va 1, 2, 3… o le righe non sono in ordine di X.
  Un intervallo è *Da* e/o *A* (estremi compresi, un lato vuoto non ha limite), dentro o — spuntando — fuori; una
  condizione si scrive come una formula di colonna (`col1 > 3000`, `1000 < col1 < 2000`, `col1 < 500 or col1 > 4000`,
  `row > 3000`). **Prima di escludere** la finestra mostra la condizione che ne risulta e quante righe prende, da quale
  riga a quale, e quante sono già escluse; *Escludi* resta spento finché non uscirebbe nessuna riga nuova. Le righe
  escluse si comportano come prima: croci grigie nel grafico, fuori da ogni analisi, che si riesegue da sola; Annulla
  le riporta.
- La modifica è conservata come condizione, non come elenco di righe, quindi *Da dove viene* e i progetti mostrano ciò
  che è stato chiesto. Nelle condizioni `row` è il numero della riga come lo mostra la tabella (una colonna chiamata
  `row` ha la precedenza); una riga con una cella vuota in una colonna della condizione resta com’è. Una condizione che
  non trova righe, o che non è un confronto, è segnalata (un nome sconosciuto elenca le colonne).
- **Versione 0.2.10.** I progetti salvati dalla 0.2.9 e dalle versioni precedenti si aprono così come sono (stesso
  formato, versione 1); un progetto con punti esclusi per intervallo o con una condizione richiede la 0.2.10 per aprirsi.

---

# π-plotter 0.2.9

**Normalised curves, for comparing spectra; the data of a picture of a graph; tables saved as CSV or Excel.**
*Italiano più sotto.*

## What's new

- **Reading the data of a picture of a graph** (the "reverse plot"): open a picture (PNG, JPEG, TIFF…) of a graph — a
  figure of a paper, a scan, a screenshot — and press *⌖ Read the data of this graph…*. Calibrate with two points on each
  axis (linear or logarithmic; a slightly rotated scan is read correctly), then read each curve: a line by its colour
  (one point per column of pixels, followed where it crosses another), the markers of a scatter plot (the centre of each
  symbol) or point by point; a box keeps out the legend or labels of the same colour. The wheel zooms, a magnifier shows
  the pixel clicked, the points read appear on the picture at once. *Make the table and plot it* adds the table to the
  loaded files (a column `curve` for several curves) and draws it; it is a data set like any other, made again from its
  source (`{'digitize': {file_id, axes, series, xname, yname}}`, a new kind in `sources.py` and the project schema), so it
  is kept in projects and can be opened again to change how it was read (`piplotter/digitize.py`,
  `piplotter/service/digitize.py`, `web/digitize.js`; `/api/digitize/picture`, `/api/digitize/preview`, `/api/digitize`).
  Accuracy is about a pixel (0.2 % of a 600-pixel axis in the tests). The picture is drawn at the shape it is shown
  at, so a click lands on the pixel under the pointer, zoomed or not, whatever the size of the window. Each axis point gives
  the value of one axis — X1, X2 side by side, Y1, Y2 one above the other, not the corners of the graph: a dashed
  line through each point shows where its value lies, the X and Y under the pointer are shown once calibrated, and Y
  points clicked side by side (which made every curve a straight line) are refused with a message. The digitiser's
  messages are in the language of the page. The manual explains the calibration step by step (section 2.6), with a
  picture of a right and a wrong one and a table of the usual mistakes.
- **Tables saved as files**: *⤓ CSV* and *⤓ Excel* in the bar of the Data table (and in the digitiser) save the whole
  table — CSV in UTF-8 with its mark, so spreadsheets read the accents, or `.xlsx` with openpyxl, installed when first
  needed; excluded rows are left out (`/api/table/export`).
- **Normalise** (new card under *Series*): every curve of the figure scaled on its own — **highest value = 1**,
  **highest |value| = 1** (bands up and down: CD, derivatives), **from 0 to 1** (min–max), **area = 1** (trapezoid
  rule) or **value at one X = 1** (interpolated) — optionally looking for the highest value, the lowest or the area only
  between two X (the band of interest at 1 even when another one is higher). Each Y column, each group of the colour
  column and each other file of the figure is normalised apart; error columns follow their curve and excluded points the
  same factor; the automatic Y label says so. The data are not changed: the figure description gets a `normalize`
  part (`{'mode', 'xmin', 'xmax', 'at'}`, figure schema version 1, older figures read as not normalised), drawn by
  `plotting.normalize_frame` / `figure_data`, so exports — the Python script too — and the interactive HTML repeat it.
- **Analyses see the curves as drawn**: on a normalised figure the analyses, the batch, the other files and the
  points clicked on the figure (`/api/table/nearest` takes the figure) use the normalised curves; the result says so.
  Changing the normalisation of a copy runs its analyses again (layers keep their style and place). A curve that cannot
  be normalised is named in a message in the language of the page.
- **Version 0.2.9.** Projects saved by 0.2.8 and earlier open as they are (same format, version 1); a digitised
  table is a new kind of source, so a project holding one needs 0.2.9 to open.

## Italiano

**Curve normalizzate, per confrontare spettri; i dati dell’immagine di un grafico; tabelle salvate in CSV o Excel.**

- **Leggere i dati dell’immagine di un grafico** (il «grafico al contrario»): apri un’immagine (PNG, JPEG, TIFF…) di un
  grafico — una figura di un articolo, una scansione, una schermata — e premi *⌖ Leggi i dati di questo grafico…*. Calibra
  con due punti per asse (lineare o logaritmico; una scansione un po’ storta si legge correttamente), poi leggi ogni
  curva: una linea dal suo colore (un punto per colonna di pixel, seguita dove ne incrocia un’altra), i marcatori di un
  grafico a dispersione (il centro di ogni simbolo) o punto per punto; un riquadro lascia fuori legenda o etichette dello
  stesso colore. La rotella ingrandisce, una lente mostra il pixel cliccato, i punti letti compaiono subito
  sull’immagine. *Crea la tabella e tracciala* aggiunge la tabella ai file caricati (una colonna `curve` per più curve) e
  la disegna; è un insieme di dati come gli altri, rifatto dalla sua sorgente (un nuovo tipo `digitize`), quindi resta
  nei progetti e si può riaprire per cambiare come è stata letta. Precisione: circa un pixel (0,2 % di un asse di 600
  pixel nei test). L’immagine è disegnata con le proporzioni con cui è mostrata, quindi un clic cade sul pixel sotto il
  puntatore, ingrandita o no, qualunque sia la dimensione della finestra. Ogni punto degli assi dà il valore di un
  solo asse — X1, X2 affiancati, Y1, Y2 uno sopra l’altro, non gli angoli del grafico: una linea tratteggiata per ogni
  punto mostra dove sta il suo valore, calibrati gli assi compaiono la X e la Y sotto il puntatore, e punti Y cliccati
  affiancati (che facevano di ogni curva una retta) sono rifiutati con un messaggio. I messaggi del digitalizzatore
  sono nella lingua della pagina. Il manuale spiega la calibrazione passo per passo (sezione 2.6),
  con l’immagine di una giusta e di una sbagliata e una tabella degli errori più comuni.
- **Tabelle salvate in file**: *⤓ CSV* e *⤓ Excel* nella barra della Tabella dati (e nel digitalizzatore) salvano
  l’intera tabella — CSV in UTF-8 con il suo marcatore, così i fogli di calcolo leggono gli accenti, o `.xlsx` con
  openpyxl, installato al primo uso; le righe escluse restano fuori.
- **Normalizza** (nuovo riquadro sotto *Serie*): ogni curva del grafico scalata per conto suo — **valore massimo = 1**,
  **massimo |valore| = 1** (bande in su e in giù: CD, derivate), **da 0 a 1** (min–max), **area = 1** (regola dei
  trapezi) o **valore a una X = 1** (interpolato) — facoltativamente cercando massimo, minimo o area solo fra due X (la
  banda che interessa a 1 anche quando un’altra è più alta). Ogni colonna Y, ogni gruppo della colonna dei colori e ogni
  altro file del grafico è normalizzato a parte; le colonne d’errore seguono la loro curva e i punti esclusi lo stesso
  fattore; l’etichetta Y automatica lo dice. I dati non cambiano: la descrizione del grafico ha una parte `normalize`
  (schema del grafico versione 1; i grafici precedenti si leggono come non normalizzati), così le esportazioni — anche lo
  script Python — e l’HTML interattivo la ripetono.
- **Le analisi vedono le curve come sono disegnate**: su un grafico normalizzato le analisi, l’elaborazione in serie,
  gli altri file e i punti cliccati sul grafico usano le curve normalizzate; il risultato lo dice. Cambiare la
  normalizzazione di una copia ne riesegue le analisi (i livelli mantengono stile e posizione). Una curva che non si può
  normalizzare è indicata in un messaggio nella lingua della pagina.
- **Versione 0.2.9.** I progetti salvati dalla 0.2.8 e dalle versioni precedenti si aprono così come sono (stesso
  formato, versione 1); una tabella digitalizzata è un nuovo tipo di sorgente, quindi un progetto che ne contiene una
  richiede la 0.2.9 per aprirsi.

---

# π-plotter 0.2.8

**Starting from zero; the profile line on a 3D surface; values read on every figure.**
*Italiano più sotto.*

## What's new

- **Clear the cache** (broom button in the top bar): after asking, the work on screen is closed, the files opened in
  this session and the console's variables are forgotten, and the service empties what it keeps to be quicker — the
  data sets in memory and the sources they were made from, the 3D views, the module versions read from PyPI and the
  import checks (made again in the background); the page reloads empty (`/api/cache/clear`,
  `piplotter/service/cache.py`). Saved projects, the files on your disk, your plugins and the installed modules are
  never touched. The autosaved copy of the last work stays recoverable unless you tick it; the preferences of the
  browser (language, theme, default style, export format) are reset only when ticked.
- **The profile line on a 3D surface**: *Matrix: profile along a line* has a new tick, *On a 3D surface: keep the line
  drawn over it* (off by default). With it, the copy of a 3D surface shows the path of the profile on the surface, at
  its height, in front of it and edged in white so it reads on any colour map — in the figure Matplotlib draws (and
  exports) and in the rotatable preview (`web/view3d.js`) alike. Analysis layers have a new field, `z` (plugins:
  `r.overlay(..., z='column')`; figure schema: `$defs/layer.z`): on 3D figures only layers with heights are drawn; the
  interactive HTML export draws them too.
- **Values read on every figure**: on any figure with 2D axes the values under the mouse are written in a box beside
  it, aiming with the mouse pointer or with an × sight and its guide lines (two buttons at the bottom left of the
  figure; the choice is kept in the browser). A click pins a point — on lines and scatters the nearest point of the
  data with its column, row and exact values (`/api/table/nearest` now also returns them), elsewhere the place
  clicked; × or Esc removes it. Every box is placed where it covers none of the figure's texts, legend and boxes of
  values (the draggable texts the service lists), nor the buttons over the figure, nor the other box. The broom icon of
  *Clear the cache* is drawn more clearly.
- **Fixed with pyarrow installed**: pandas 3 then hands the number patterns of the tables to RE2, which rejected them —
  every analysis returning a table (compare groups, descriptive statistics…) failed with an error; they work again. A
  bar chart with a text column as Y now says that the column is not numeric instead of stopping with a pandas error.
- **Version 0.2.8.** Projects saved by 0.2.7 and earlier open as they are (same format, version 1).

## Italiano

**Ripartire da zero; la linea del profilo su una superficie 3D; valori letti su ogni grafico.**

- **Svuota la cache** (pulsante con la scopa nella barra in alto): dopo la conferma il lavoro sullo schermo viene
  chiuso, i file aperti in questa sessione e le variabili della console vengono dimenticati, e il servizio svuota ciò
  che tiene per fare prima — i dati in memoria e le sorgenti da cui sono stati fatti, le viste 3D, le versioni dei
  moduli lette da PyPI e i controlli degli import (rifatti in background); la pagina si ricarica vuota
  (`/api/cache/clear`, `piplotter/service/cache.py`). I progetti salvati, i file sul tuo disco, i tuoi plugin e i
  moduli installati non vengono mai toccati. La copia salvata in automatico dell’ultimo lavoro resta recuperabile se
  non la spunti; le preferenze del browser (lingua, tema, stile predefinito, formato di esportazione) si azzerano solo
  se spuntate.
- **La linea del profilo su una superficie 3D**: *Matrice: profilo lungo una linea* ha una nuova spunta, *Su una
  superficie 3D: tieni la linea disegnata sopra* (spenta in partenza). Con la spunta, la copia di una superficie 3D
  mostra il percorso del profilo sulla superficie, alla sua altezza, davanti a essa e bordato di bianco così si legge
  su qualsiasi mappa di colore — nella figura disegnata (ed esportata) da Matplotlib come nell’anteprima ruotabile
  (`web/view3d.js`). I livelli delle analisi hanno un nuovo campo, `z` (plugin: `r.overlay(..., z='colonna')`; schema
  del grafico: `$defs/layer.z`): sui grafici 3D si disegnano solo i livelli con un’altezza; anche l’esportazione HTML
  interattiva li disegna.
- **Valori letti su ogni grafico**: su qualsiasi grafico con assi 2D i valori sotto il mouse sono scritti in un
  riquadro accanto, mirando con il puntatore del mouse o con un mirino a × e le sue linee guida (due pulsanti in basso a
  sinistra della figura; la scelta resta nel browser). Un clic fissa un punto — su linee e dispersioni il punto dei dati
  più vicino con colonna, riga e valori esatti (`/api/table/nearest` ora restituisce anche questi), altrove il punto
  cliccato; × o Esc lo toglie. Ogni riquadro è messo dove non copre testi, legenda e riquadri di valori della figura (i
  testi trascinabili che il servizio elenca), né i pulsanti sopra la figura, né l’altro riquadro. L’icona con la scopa
  di *Svuota la cache* è disegnata in modo più chiaro.
- **Corretto con pyarrow installato**: pandas 3 passa allora a RE2 i modelli dei numeri delle tabelle, che li rifiutava —
  ogni analisi che restituisce una tabella (confronto fra gruppi, statistica descrittiva…) falliva con un errore; ora
  funzionano di nuovo. Un grafico a barre con una colonna di testo come Y ora dice che la colonna non è numerica invece
  di fermarsi con un errore di pandas.
- **Versione 0.2.8.** I progetti salvati dalla 0.2.7 e dalle versioni precedenti si aprono così come sono (stesso
  formato, versione 1).

---

# π-plotter 0.2.7

**Figure descriptions mended in one place; palettes and colour maps checked.**
*Italiano più sotto.*

## What's new

- **Older figure descriptions completed by the service**: a description that lacks parts of the figure — written
  before they existed, as the inset before 0.2.4 — is completed with their defaults when it is brought up to date
  (`schema.complete_spec`, with `SPEC_UPGRADES`), so the page receives descriptions it can use as they are and no
  longer mends them itself. The figure drawn does not change.
- **Palettes and colour maps checked**: in the figure's schema the colour palette and the colour map are now one of
  the catalogue's (the palette may also be `style`, the colours of the style sheet). A description or project with a
  name π-plotter does not know — made by a later version — is refused with the list of the known ones, instead of
  being drawn with another palette without a word (a colour map it did not know stopped the drawing with an error).
  Every name the page offers is accepted, so projects saved until now open as before.
- **Version 0.2.7.** Projects saved by 0.2.6 and earlier open as they are (same format, version 1).

## Italiano

**Descrizioni dei grafici sistemate in un posto solo; tavolozze e mappe di colore controllate.**

- **Descrizioni vecchie completate dal servizio**: una descrizione a cui mancano parti del grafico — scritta prima
  che esistessero, come l’inserto prima della 0.2.4 — viene completata con i loro valori predefiniti quando è portata
  alla versione attuale (`schema.complete_spec`, insieme a `SPEC_UPGRADES`), così la pagina riceve descrizioni che può
  usare così come sono e non le corregge più da sé. Il grafico disegnato non cambia.
- **Tavolozze e mappe di colore controllate**: nello schema del grafico la tavolozza e la mappa di colore sono ora una
  di quelle del catalogo (la tavolozza può anche essere `style`, i colori del foglio di stile). Una descrizione o un
  progetto con un nome che π-plotter non conosce — fatto da una versione successiva — è rifiutato con l’elenco di
  quelli conosciuti, invece di essere disegnato con un’altra tavolozza senza dirlo (una mappa di colore sconosciuta
  fermava il disegno con un errore). Ogni nome che la pagina propone è accettato, quindi i progetti salvati finora si
  aprono come prima.
- **Versione 0.2.7.** I progetti salvati dalla 0.2.6 e dalle versioni precedenti si aprono così come sono (stesso
  formato, versione 1).

---

# π-plotter 0.2.6

**Analyses suggested from data, more of them; where every data set comes from, as data — and shown under each result.**
*Italiano più sotto.*

## What's new

- **Suggested for this figure**: every built-in analysis now says in its `PLUGIN['suits']` which figures it suits,
  with the score and the reason, as plugins could already; the advisor keeps in one table (`RULES` in
  `piplotter/advisor.py`) only what needs several facts together or comes with starting parameters. `suits` reads
  new facts — what the figure is (`figure`), what its signal is (`signal`), several curves, columns, decay, x in cm⁻¹ —
  and conditions such as `{'not': …}` or `{'min': 2}`; see `PLUGINS.md`. The older form keeps working. The suggestions
  are the same as in 0.2.5: a new test (`tests/test_advisor_golden.py`) holds them for 33 reference figures and for
  every combination of facts.
- **Six more analyses are suggested**: survival curves (Kaplan–Meier) first and Cox regression when y holds only
  0 and 1 (events); the two-way ANOVA when values per group are also coloured by a second category; the contingency
  table (χ², Fisher) when x and colour are two categories; spots and particles for a matrix; decimation for a signal
  of 20 000 points or more. They come with new facts that `suits` can read: what the y and colour columns hold
  (`ykind`, `hue_kind`), 0/1 events (`events`), the number of rows (`rows`). Nothing else in the list changes.
- **Where the data come from, as data**: the six kinds of source a data set is made from (a file, an example, a
  blank table, edits, an analysis, a batch) are one table (`piplotter/sources.py`): the fields of each, how it is made
  again, what it comes from. The project and figure schemas describe each kind (`$defs/source_<kind>`; still version
  1, saved projects match); a source that is unknown or incomplete is refused saying what is missing. Opening a
  project with many copies of one result runs the analysis once: a data set made from the same source is reused
  (made anew after the analyses are reloaded). `provenance.json` of the Python export lists every step, edits
  included. Projects saved by 0.2.3 and 0.2.4 open with the same data (checked by a test on projects saved by them).
- **Where it comes from**: under every result, a closed list of the steps that made it — the file (or example, or
  table typed in), the changes made by hand (cells, formulas, excluded points…), each analysis with its parameters; a
  batch lists them for each of its files. In English and Italian, like the rest of the page.
- **Clearer messages for documents that do not match**: where a document can take several forms (the kinds of
  source), the message is about the form it names (`files[0].source: “parent” is missing`), or lists the keys it
  could have when it names none. Two new paths of the page tests: a figure description that does not match shows the
  place of the problem in the figure's error box, a project that does not match is refused with it.
- **Version 0.2.6.** Projects saved by 0.2.5, 0.2.4 and 0.2.3 open as they are (same format, version 1).

## Italiano

**Analisi suggerite dai dati, e più numerose; da dove viene ogni insieme di dati, come dati — e mostrato sotto ogni
risultato.**

- **Suggerite per questo grafico**: ogni analisi inclusa dice ora nel suo `PLUGIN['suits']` a quali grafici è
  adatta, con punteggio e motivo, come già potevano fare i plugin; il consigliere tiene in una tabella (`RULES` in
  `piplotter/advisor.py`) solo ciò che richiede più fatti insieme o porta parametri iniziali. `suits` legge fatti
  nuovi — che cosa è il grafico (`figure`), che cosa è il suo segnale (`signal`), più curve, colonne, decadimento, x in
  cm⁻¹ — e condizioni come `{'not': …}` o `{'min': 2}`; vedi `PLUGINS.md`. La forma precedente continua a funzionare.
  I suggerimenti sono gli stessi della 0.2.5: un nuovo test (`tests/test_advisor_golden.py`) li conserva per 33
  grafici di riferimento e per ogni combinazione di fatti.
- **Sei analisi in più vengono suggerite**: le curve di sopravvivenza (Kaplan–Meier) per prime e la regressione di
  Cox quando la y contiene solo 0 e 1 (eventi); l’ANOVA a due vie quando i valori per gruppo sono colorati anche da una
  seconda categoria; la tabella di contingenza (χ², Fisher) quando x e colore sono due categorie; spot e particelle per
  una matrice; la decimazione per un segnale di 20 000 punti o più. Arrivano con fatti nuovi che `suits` può leggere:
  che cosa contengono le colonne y e del colore (`ykind`, `hue_kind`), eventi 0/1 (`events`), il numero di righe
  (`rows`). Nient’altro dell’elenco cambia.
- **Da dove vengono i dati, come dati**: i sei tipi di sorgente da cui nasce un insieme di dati (un file, un
  esempio, una tabella vuota, modifiche, un’analisi, una serie) sono una tabella (`piplotter/sources.py`): i campi di
  ciascuno, come si ricostruisce, da che cosa viene. Gli schemi del progetto e del grafico descrivono ogni tipo
  (`$defs/source_<tipo>`; ancora versione 1, i progetti salvati corrispondono); una sorgente sconosciuta o incompleta è
  rifiutata dicendo che cosa manca. Aprire un progetto con molte copie di uno stesso risultato esegue l’analisi una
  volta sola: un insieme di dati fatto dalla stessa sorgente viene riusato (rifatto dopo che le analisi sono state
  ricaricate). `provenance.json` dell’esportazione Python elenca ogni passo, modifiche comprese. I progetti salvati
  dalla 0.2.3 e dalla 0.2.4 si aprono con gli stessi dati (verificato da un test su progetti salvati da loro).
- **Da dove viene**: sotto ogni risultato, un elenco chiuso dei passi che l’hanno prodotto — il file (o l’esempio,
  o la tabella scritta a mano), le modifiche fatte a mano (celle, formule, punti esclusi…), ogni analisi con i suoi
  parametri; una serie li elenca per ciascuno dei suoi file. In inglese e in italiano, come il resto della pagina.
- **Messaggi più chiari per i documenti che non corrispondono**: dove un documento può avere più forme (i tipi di
  sorgente), il messaggio riguarda la forma che nomina (`files[0].source: “parent” is missing`), o elenca le chiavi
  che potrebbe avere quando non ne nomina nessuna. Due nuovi percorsi nei test della pagina: una descrizione del
  grafico che non corrisponde mostra il punto del problema nel riquadro degli errori, un progetto che non corrisponde
  è rifiutato indicandolo.
- **Versione 0.2.6.** I progetti salvati dalla 0.2.5, dalla 0.2.4 e dalla 0.2.3 si aprono così come sono (stesso
  formato, versione 1).

---

# π-plotter 0.2.5

**Sturdier inside: a service in parts, one table of routes, and versioned documents checked against their schema.**
*Italiano più sotto.*

## What's new

- **Inside the service**: one module per area (files, tables, projects, console, analyses, figures) and one table
  of routes instead of a chain of tests; every request body is read before its route runs, so requests on one
  connection stay apart. **Versioned documents**: the figure description and the project file each carry a format
  number and have a JSON Schema (`piplotter/schemas/`, draft 2020-12); an older project is brought up to date when it
  opens, a description that does not match is refused with the place of the problem (`views[0].spec.kind: 'nope' is
  not one of …`), one from a newer π-plotter asks to update. Checked with the standard library only; the same
  verdicts as the reference `jsonschema` validator on 2 914 descriptions and projects (those the page sends, and
  altered copies).
- **Inside the page**: the keys of its state that other parts react to (data, figure, copies, tab, language)
  change only through one function that announces what changed; a test fails if any part writes them directly.
- **Version 0.2.5.** Projects saved by 0.2.4 and 0.2.3 open as they are: their figures are numbered version 1 when
  they open.

## Italiano

**Più solido dentro: un servizio in parti, una tabella delle rotte e documenti con versione controllati sul loro
schema.**

- **Dentro il servizio**: un modulo per area (file, tabelle, progetti, console, analisi, grafici) e una tabella
  delle rotte invece di una catena di controlli; il corpo di ogni richiesta è letto prima che la sua rotta parta, così
  le richieste sulla stessa connessione restano separate. **Documenti con versione**: la descrizione del grafico e il
  file di progetto portano ciascuno un numero di formato e hanno uno schema JSON (`piplotter/schemas/`, draft
  2020-12); un progetto più vecchio viene aggiornato quando si apre, una descrizione che non corrisponde è rifiutata
  indicando il punto del problema (`views[0].spec.kind: 'nope' is not one of …`), una di un π-plotter più recente
  chiede di aggiornarlo. Il controllo usa solo la libreria standard; dà gli stessi verdetti del validatore di
  riferimento `jsonschema` su 2 914 descrizioni e progetti (quelli che la pagina invia, e loro copie alterate).
- **Dentro la pagina**: le chiavi del suo stato a cui le altre parti reagiscono (dati, grafico, copie, scheda,
  lingua) cambiano solo attraverso una funzione che annuncia cosa è cambiato; un test fallisce se una parte le scrive
  direttamente.
- **Versione 0.2.5.** I progetti salvati dalla 0.2.4 e dalla 0.2.3 si aprono così come sono: i loro grafici
  vengono numerati versione 1 all’apertura.

---
# π-plotter 0.2.4

**Every gap of the roadmap closed, down to its last items: statistics, images, layouts, the console.**
*Italiano più sotto.*

## What's new
- **Large projects**: *Save project* writes the .piplot to disk and the browser downloads it in pieces
  through a one-off link, so a project with many GB of data is never held in memory, neither in π-plotter nor in
  the page.
- **Outdated results are marked**: after a table edit, the numbers only in the analysis panel and the analyses
  made from a result run again too; until then the tabs show ⟳. A result that cannot run on the changed table (the
  column it was made from is gone) is marked **!** with *Run again*, and never quietly takes another column. Fixed:
  renaming a column while a copy of the figure is on screen took it out of the figure and broke the original one.
- **Constraints in the global fit**: *Constraints* ties parameters together — `A2 = 2*A1` on every curve,
  `A[2] = 2*A[1]` between curves. A constrained parameter is computed, not fitted; its error is propagated from the
  covariance of the fit (checked against the same model written as a custom formula).
- **Batch on chosen files or on a folder**: *Choose the files* leaves some loaded files out; *Run on a folder…*
  runs the analysis on every file of a folder like the one on screen without adding them to the loaded files (read
  for the batch only, kept in projects).
- **Layouts with panels of different sizes**: in *Layout of figures*, ↔ and ↕ make a figure span several
  columns or rows (a wide panel over two small ones). **Each side of a break its own length**: *X sides* / *Y sides*
  (`1:3`, `equal`) instead of the same scale on both sides.
- **Decimation (keep the peaks)**: a very long signal reduced to a few thousand points that keep its peaks (LTTB,
  min/max per slice); lines of more than 100,000 points are drawn from their min/max per slice of the x shown —
  the same picture in about half the time. **Matrix filters**: low-pass and high-pass (Butterworth, 2D FFT) and
  edges (Sobel).
- **More statistics**: *ANOVA: two-way, repeated measures, mixed model* (interaction, type II/III, partial η²;
  Mauchly's test with Greenhouse–Geisser and Huynh–Feldt; random intercept per subject with the intraclass
  correlation) and *Cox regression* (hazard ratios, Harrell's C, proportional-hazards check). Repeated measures are
  computed from orthonormal contrasts: statsmodels' AnovaRM returns an empty table with pandas 3.
- **Images**: *Matrix: find spots / particles* (threshold n σ above the background or Otsu; area, diameter,
  centroid, peak, integral of each spot); polygon regions in *Matrix: statistics of a region*; a colour picture
  offers luminance, red, green and blue as tables, and *R, G, B as three files* opens the channels at once.
- **Python console**: **Tab** completes names (variables, attributes, the columns inside `df["…`); **Run on every
  file** runs the code once per open file (`df` that file, `name` its name) and gathers the value of each last line —
  a number, a dict, a Series, a result of `run()` — into one table, one row per file; the code run is saved in
  projects and comes back with *Run it again*.
- **Version 0.2.4.** Projects saved by 0.2.3 open as they are.

## Italiano

**Ogni lacuna della roadmap chiusa, fino alle ultime voci: statistica, immagini, composizioni, la console.**

- **Progetti grandi**: *Salva progetto* scrive il .piplot su disco e il browser lo scarica a pezzi tramite un
  link usabile una volta sola, così un progetto con molti GB di dati non sta mai tutto in memoria, né in π-plotter né
  nella pagina.
- **Risultati superati segnalati**: dopo una modifica della tabella vengono rieseguiti anche i numeri presenti solo
  nel riquadro delle analisi e le analisi fatte su un risultato; nel frattempo le schede mostrano ⟳. Un risultato che
  non si può eseguire sulla tabella cambiata (la colonna da cui è fatto non c’è più) è segnato **!** con *Riesegui*, e
  non prende mai un’altra colonna di nascosto. Corretto: rinominare una colonna con una copia del grafico sullo schermo
  la toglieva dal grafico e rompeva quello originale.
- **Vincoli nel fit globale**: *Vincoli* lega i parametri tra loro — `A2 = 2*A1` su ogni curva, `A[2] = 2*A[1]`
  tra curve. Un parametro vincolato è calcolato, non adattato; il suo errore è propagato dalla covarianza del fit
  (verificato con lo stesso modello scritto come formula personalizzata).
- **Serie sui file scelti o su una cartella**: *Scegli i file* lascia fuori alcuni file caricati; *Esegui su una
  cartella…* esegue l’analisi su ogni file di una cartella simile a quello sullo schermo senza aggiungerli ai file
  caricati (letti solo per la serie, conservati nei progetti).
- **Composizioni con pannelli di dimensioni diverse**: in *Composizione di figure*, ↔ e ↕ fanno occupare a una
  figura più colonne o righe (un pannello largo sopra due piccoli). **Ogni lato di un’interruzione con la sua
  lunghezza**: *Lati X* / *Lati Y* (`1:3`, `uguali`) invece della stessa scala sui due lati.
- **Decimazione (conserva i picchi)**: un segnale molto lungo ridotto a poche migliaia di punti che ne conservano
  i picchi (LTTB, min/max per intervallo); le linee di oltre 100 000 punti sono disegnate dai min/max di ogni
  intervallo delle x mostrate — la stessa immagine in circa metà del tempo. **Filtri per matrici**: passa-basso e
  passa-alto (Butterworth, FFT 2D) e bordi (Sobel).
- **Più statistica**: *ANOVA: due vie, misure ripetute, modello misto* (interazione, tipo II/III, η² parziale; test
  di Mauchly con Greenhouse–Geisser e Huynh–Feldt; intercetta casuale per soggetto con la correlazione intraclasse)
  e *Regressione di Cox* (hazard ratio, C di Harrell, verifica dei rischi proporzionali). Le misure ripetute sono
  calcolate con contrasti ortonormali: AnovaRM di statsmodels restituisce una tabella vuota con pandas 3.
- **Immagini**: *Matrice: trova spot / particelle* (soglia n σ sopra il fondo o Otsu; area, diametro, baricentro,
  picco, integrale di ogni spot); regioni poligonali in *Matrice: statistiche di una regione*; un’immagine a colori
  offre luminanza, rosso, verde e blu come tabelle, e *R, G, B come tre file* apre i canali insieme.
- **Console Python**: **Tab** completa i nomi (variabili, attributi, le colonne dentro `df["…`); **Esegui su ogni
  file** esegue il codice una volta per ogni file aperto (`df` quel file, `name` il suo nome) e raccoglie il valore
  di ogni ultima riga — un numero, un dict, una Series, un risultato di `run()` — in un’unica tabella, una riga per
  file; il codice eseguito è salvato nei progetti e torna con *Eseguilo di nuovo*.
- **Versione 0.2.4.** I progetti salvati dalla 0.2.3 si aprono così come sono.

---

# π-plotter 0.2.3

**The user manual in Italian too, and editable IR assignments.**
*Italiano più sotto.*

## What's new
- The built-in manual is now available in **Italian** as well as English, with **the same pictures** (they show the
  English interface). The **Manual** button opens it in the language the program is set to; **EN / IT** at the top
  right of the manual switches it, and `/manual?lang=it` opens the Italian one directly.
- The Italian text (`manual/MANUAL.it.md`) uses the names of the Italian interface for buttons and menus, and gives the
  English name from the pictures in brackets where it helps.
- A test checks that the two manuals keep the same sections, pictures, tables and boxes, so they stay in step when the
  manual is updated. The page of the manual is translated too (contents, back link).
- In **IR peak assignment** the table of assignments can be **edited**. Write your own **label**, **most likely**
  (vibration), **group** (the groups of the table are suggested) or **note** in any row, **add a peak** the program
  did not find (a position in cm⁻¹, with or without an assignment), or remove one with ✕. **Apply** runs the analysis
  again: your rows are highlighted and marked *you* in the new **assigned by** column, they replace the table's
  candidates (which stay under *alternatives*), and the labels on the figure and the *groups compatible with the
  peaks* follow.
- Your assignments are kept when you run the analysis again with other options, and cleared by **Restore the table's
  assignments** or **Reset**.
- For plugin authors: `r.table(..., edit={…})` makes any table editable, and `hidden: True` keeps a parameter out of
  the form (see PLUGINS.md).
- **Several files in one graph**: clicking another file in *Loaded files* (to analyse its curve) now keeps the figure
  (same kind, style and curves; each file keeps its columns and its colour, since files are drawn in the order of the list) instead of rebuilding it from that file's defaults, which
  turned Lines into a histogram with no Y column. Choosing Lines, Scatter… with no Y column now takes the first
  numeric one, instead of refusing every redraw ("Choose at least one Y column", error 422) until one was ticked.
- **Gaussian distribution of a column** fits real Gaussians again: the fit started from an upside-down peak when the
  values filled most of the histogram (e.g. MD dihedrals); it now starts from the mean and spread of the values and keeps
  the baseline C ≥ 0. With a histogram of the column on screen (other files may be in it too) the Gaussian is drawn
  **over your histogram's bars**, on a copy of the figure (option to keep the figure of its own). Run it on each file
  of a combined figure: all the Gaussians gather on **one copy**.
- **Fitted values in the figure**: every *Curve fitting* (and the Gaussian recipe) writes a box with its values (e.g.
  mean, μ, σ, FWHM, R², errors to two significant digits) above its curve, in the curve's colour; drag it, double-click
  to rewrite it (several lines), or untick *values in the figure* under *Overlays*. The y axis makes room for it.
- **Data table as a spreadsheet**: type in cells, paste blocks from Excel / LibreOffice, add or delete rows and columns,
  rename columns, fill a column with a formula (`sqrt(A) * 2`, `col("time (s)") / 60`, `A - mean(A)`…), undo. **＋ New
  table** starts from an empty one. Every change is a new version of the table (the file is never changed); its list of
  operations is kept, so the table is rebuilt after a restart. Rows are shown by pages of 200.
- **Analyses suggested for the figure**: the Analysis panel proposes the analyses that suit the figure on screen
  (histogram → Gaussian / distributions; spectrum → baseline, peaks, peak fit, IR assignment; decaying signal →
  kinetics, exponential fit; time series → mean with true error, equilibration, ACF; groups → comparison; cloud of
  points → X–Y relation), each with its reason and starting values. Plugins can declare what they suit (`'suits'`).
- **Projects (.piplot)**: *Save project* writes the whole work in one file — the data files (embedded, so the project
  opens on any computer), table edits, tables written by hand, the figure, its copies with analyses and their values,
  result figures, the analyses' parameters. *Open project* (or dropping the file on the page) rebuilds everything from
  the sources: the analyses run again with the same data and settings. The format is versioned (a newer project asks
  to update π-plotter) and checked on opening (damaged archives, paths outside the archive, size limit).
- **Excluding points**: choose rows in the Data table (*Exclude n rows*) or click points on the figure (*✕ Exclude
  points on the figure…*, click again to bring one back). Excluded rows stay in the table (struck through), are drawn
  as grey crosses (*excluded* in the legend) and are left out of every analysis — e.g. a straight-line fit pulled by a
  wild point returns to the true slope. The exclusions are part of the table's list of edits (projects, Undo).
- **Autosave**: the work on screen is kept on disk a few seconds after each change (`~/.piplotter/autosave/`,
  with a copy of the data files); after the browser, the computer or π-plotter stopped, the next start offers to
  recover it. The copy of the session before is kept too.
- **Python console**: a *Python* tab runs code on the open data — `df` (the data of the figure), `files`, `np`, `pd`,
  `plt`, `run("analysis", …)` for the analyses of π-plotter, `new_table(frame, "name")` to open a result as a table
  (plotted, edited, saved in projects). Printed text, the value of the last line (tables as tables) and Matplotlib
  figures are shown; variables stay between runs. It runs in a Python process of its own: *Stop* ends a run that
  does not finish without touching the program, *Forget variables* starts afresh.
- **Matrices and images**: a table whose columns are named by their x (the first column the y of each row — the
  "XYZ matrix" of many instruments) is recognised as a matrix and drawn as a heat map, contour or 3D surface with
  numeric axes; **images** (PNG, JPEG, TIFF 8/16 bit, BMP, GIF, WebP) open as matrices of intensities, upright. New
  analyses in *Matrices & images*: **profile** along a segment clicked on the figure (or a row, a column), **statistics
  of a region** (mean, SD, extremes with position, sum, volume, centroid), **smooth & filter** (Gaussian, median,
  moving average, background plane, normalise, 2D FFT power spectrum) and **reshape & convert** (crop, bin, resample,
  transpose, flip, rotate, matrix ↔ X, Y, Z, scattered points gridded). New example: *2D map*.
- **Axis breaks**: in *Axes & ticks*, *＋ X break / Y break on the figure* (drag across the range) or typed
  (`12 – 95; 200 – 300`, dates too) leaves out ranges of an axis: each shrinks to a narrow gap marked // on the frame,
  both sides keep the same scale and their own ticks, curves are not joined across a gap of x. Analysis curves,
  reference lines, inset, value boxes, zoom and points clicked on the figure follow the broken axis; saved with the
  figure and in projects.
- **Correlation matrix in a layout**: a *Correlation* figure among the panels of *＋ Layout* stopped the whole
  layout with “'SubFigure' object has no attribute 'get_size_inches'”; it is now drawn (as are value boxes that
  stack in a panel). A test draws every plot kind as a panel.
- **Statistics**: *Compare groups* adds the **Friedman** test (the same subjects under three or more conditions) and
  picks the pairwise comparisons that suit the test — Tukey HSD after ANOVA, **Games–Howell** after Welch's ANOVA,
  **Dunn** (Holm-corrected) after Kruskal–Wallis, Wilcoxon pairs (Holm) after Friedman. New analyses: **Contingency
  table** (χ² of independence, Fisher's exact test and odds ratio for 2×2, Cramér's V, adjusted residuals; from two
  category columns or from counts), **Principal components (PCA)** (explained variance, loadings, scores plot coloured
  by group), **Cluster analysis** (k-means or Ward, the number of clusters chosen by the silhouette, every row with its
  cluster) and **Survival** (Kaplan–Meier curves with 95 % bands, median survival, log-rank test). The Analysis panel
  suggests PCA and clustering for tables of many numeric columns.
- **Signal tools**: *Interpolation & resampling* (linear, cubic spline, PCHIP, Akima, smoothing spline; onto an even
  grid, a step, another file's x or values written), *Frequency filter* (low-, high-, band-pass, band-stop;
  zero-phase Butterworth or ideal FFT cut), *Convolution & deconvolution* (Gaussian, Lorentzian, box, exponential
  kernel; Wiener, Richardson–Lucy) and *Arithmetic of two curves* (A − B, A + B, A × B, A ÷ B, A − k·B with k fitted,
  across files with different x). Each gives a new curve on a copy of the figure and as data.
- **Layouts of several figures**: *＋ Layout* combines the figure and its copies / result figures — each with its own
  data, kind, analyses, inset and reference lines — in one figure with letters (a), (b)…; the figures included, the
  columns and the letters are chosen in *Layout of figures*; it follows changes to its figures, exports as an image,
  PDF, SVG or EPS and is saved in projects.
- **Inset**: a region of the figure magnified in a box inside the axes — chosen by dragging a box on the figure or
  typed, in a corner, with lines to the region; same series, colours, analysis curves and reference lines.
- **Reference lines and bands**: vertical or horizontal lines at a value and shaded bands over a range, placed by
  clicking on the figure or typed, with a label (draggable, rewritable), colour and line style; also on date axes and
  in every panel; saved with the figure and in projects.
- **Clicking anchor points on a histogram works**: *Baseline*, *Peak finding*, *Peak fit*, *Integral* and
  *Smoothing* now work on the histogram on screen (its bins, counts or density) instead of the column's values in
  row order, so points picked on the figure, the peaks found and the curves drawn share the figure's axes (before,
  the clicked points — value, density — did not match the signal analysed, and the baseline came out wrong).
- **Values in the figure from any analysis**: under every result, **＋ Values in the figure…** lets you tick its
  numbers (fitted parameters with errors, R², a mean with its standard error, test statistics, rows of its tables) and
  write them in a box on the figure on screen; the box can be dragged, rewritten, recoloured, hidden or removed under
  *Overlays*, and is saved with the figure and in projects.
- **Batch analysis**: with several files loaded, **Run on all n files** runs the chosen analysis, with the settings of
  the form, on every file and gives one table, one row per file (e.g. the parameters of a fit with their errors, R²);
  the X and Y columns follow each file; files where it fails are listed apart with the reason. The table opens as a
  figure (first number against the file) and is saved in projects, rebuilt from the files.
- **Typing fast in the Data table** no longer loses a value: a cell being typed in while the previous value was
  still being saved is kept when the table is redrawn.
- **Global fit of several curves**: one model on every curve of the figure (its Y columns and the other files drawn
  with it) at once, with **shared parameters** — e.g. one lifetime τ for decays at several temperatures, fitted to all
  the data, with a smaller error — or by some curves only (`tau[1,2], tau[3-5]`), **fixed** ones (`C=0`), weights
  from the Y error columns (1/σ², with χ²_red), and the others each curve's own. With nothing shared it is a **batch fit** (the
  same numbers as fitting each curve alone). A **Fit report** table gives one row per curve (parameters ± errors, R²,
  RMSE); each curve gets its line on a copy of the figure and the shared values a box in it. Suggested by the
  Analysis panel whenever the figure has more than one curve. For plugin authors: `ctx.files` lists the files of the
  figure with their columns.
- **Analyses follow the data**: after a change to the table (a value, a paste, exclusions, Undo) the analyses on the
  copies of the figure, the result figures and the panel's numbers run again by themselves with the same settings,
  keeping their colours and the place of their value boxes.
- **Customised copies that fall behind**: a copy made with *Customise…* replaces the built-in analysis; when an
  update changes the built-in one, the list now says *your copy — the built-in one is newer*. New copies record the
  version they came from. (A copy of *Curve fitting* from 6 October had kept the fixes of this version out of reach.)
- For developers: the parts of the page tell each other what changed through events (`Bus.on` / `Bus.emit` in
  `core.js`: `dataset`, `dataset:shown`, `dataset:edited`, `view:shown`, `views:changed`, `figure:render`, `lang`,
  `modules:changed`, `session:new`, `ready`) instead of calling one another; a listener that fails does not stop the
  others.
- For developers: the page script `app.js` (2 800 lines) is split into ordered scripts (`core`, `install`, `controls`,
  `figure`, `data`, `export`, `modules`, `app`) with the same code; **browser smoke tests** (`tests/test_ui.py`,
  Playwright with the system Chrome, skipped without it) drive the main paths: example → suggestions → export, two
  files → Lines → switch → Gaussians on one copy, new table → typing → formula → undo → project save/open, errors
  reported instead of a frozen page.
- Manual (English and Italian): new paragraph in the IR assignment section; its pictures still show the table as it was.
  New sentence in *2.4 Several files at once*; new paragraphs on the editable table (2.3), suggestions (5.1) and the
  Gaussian over the histogram with the values in the figure (5.7). PLUGINS.md: `note=` and `'suits'`.

## Italiano
- Il manuale integrato ora c’è anche **in italiano**, con **le stesse immagini** (che mostrano l’interfaccia in inglese).
  Il pulsante **Manuale** lo apre nella lingua del programma; **EN / IT** in alto a destra nel manuale la cambia, e
  `/manual?lang=it` apre direttamente quello italiano.
- Il testo italiano (`manual/MANUAL.it.md`) usa i nomi dell’interfaccia italiana per pulsanti e menu e, dove serve,
  riporta tra parentesi il nome inglese visibile nelle immagini.
- Un test controlla che i due manuali abbiano le stesse sezioni, immagini, tabelle e riquadri, così restano allineati
  quando si aggiorna il manuale.
- Nell’**Assegnazione dei picchi IR** la tabella delle assegnazioni si può **modificare**. In ogni riga scrivi la tua
  **etichetta**, **più probabile** (vibrazione), **gruppo** (vengono proposti i gruppi della tabella) o **nota**,
  **aggiungi un picco** che il programma non ha trovato (una posizione in cm⁻¹, con o senza assegnazione) o toglilo
  con ✕. **Applica** riesegue l’analisi: le tue righe sono evidenziate e segnate *tu* nella nuova colonna **assegnata
  da**, sostituiscono i candidati della tabella (che restano tra le *alternative*), e le etichette in figura e i
  *gruppi compatibili con i picchi* si aggiornano.
- Le tue assegnazioni restano quando riesegui l’analisi con altre opzioni, e si cancellano con **Ripristina le
  assegnazioni della tabella** o con **Azzera**.
- Per chi scrive plugin: `r.table(..., edit={…})` rende editabile qualsiasi tabella, e `hidden: True` tiene un
  parametro fuori dal modulo (vedi PLUGINS.md).
- **Più file nello stesso grafico**: cliccare un altro file in *File caricati* (per analizzarne la curva) ora mantiene
  la figura (stesso tipo, stile e curve; ogni file tiene le sue colonne e il suo colore, perché i file sono disegnati nell’ordine dell’elenco) invece di ricostruirla dalle impostazioni di
  quel file, che trasformavano le Linee in un istogramma senza colonna Y. Scegliere Linee, Dispersione… senza colonna Y
  ora prende la prima colonna numerica, invece di rifiutare ogni ridisegno ("Choose at least one Y column", errore
  422) finché non se ne spuntava una.
- **Distribuzione gaussiana di una colonna** adatta di nuovo gaussiane vere: il fit partiva da un picco rovesciato quando
  i valori riempivano quasi tutto l’istogramma (es. diedri di MD); ora parte da media e dispersione dei valori e tiene
  la linea di base C ≥ 0. Con un istogramma della colonna sullo schermo (anche con altri file) la gaussiana è disegnata
  **sopra le barre del tuo istogramma**, su una copia del grafico (con l’opzione di tenere il grafico a parte). Eseguila
  su ogni file di un grafico combinato: tutte le gaussiane si raccolgono su **una sola copia**.
- **Valori del fit nel grafico**: ogni *Fit di curve* (e la ricetta gaussiana) scrive un riquadro con i suoi valori (es.
  media, μ, σ, FWHM, R², errori con due cifre significative) sopra la sua curva, del colore della curva; trascinalo,
  doppio clic per riscriverlo (più righe), o togli la spunta a *valori nel grafico* in *Sovrapposizioni*. L’asse y fa
  spazio al riquadro.
- **Tabella dati come foglio di calcolo**: scrivi nelle celle, incolla blocchi da Excel / LibreOffice, aggiungi o
  elimina righe e colonne, rinomina colonne, riempi una colonna con una formula (`sqrt(A) * 2`, `col("tempo (s)") / 60`,
  `A - mean(A)`…), annulla. **＋ Nuova tabella** parte da una tabella vuota. Ogni modifica è una nuova versione della
  tabella (il file non viene mai cambiato); l’elenco delle operazioni è conservato, così la tabella si ricostruisce dopo
  un riavvio. Le righe sono mostrate a pagine di 200.
- **Analisi suggerite per il grafico**: il riquadro Analisi propone le analisi adatte al grafico sullo schermo
  (istogramma → gaussiana / distribuzioni; spettro → linea di base, picchi, fit dei picchi, assegnazione IR; segnale
  che decade → cinetica, fit esponenziale; serie temporale → media con vero errore, equilibratura, ACF; gruppi →
  confronto; nuvola di punti → relazione X–Y), ognuna con il motivo e valori iniziali. I plugin possono dichiarare per
  quali grafici sono adatti (`'suits'`).
- **Progetti (.piplot)**: *Salva progetto* scrive tutto il lavoro in un file — i file di dati (incorporati, così il
  progetto si apre su qualsiasi computer), le modifiche alle tabelle, le tabelle scritte a mano, il grafico, le sue
  copie con le analisi e i loro valori, i grafici dei risultati, i parametri delle analisi. *Apri progetto* (o
  trascinando il file sulla pagina) ricostruisce tutto dalle origini: le analisi sono rieseguite con gli stessi dati e
  impostazioni. Il formato ha una versione (un progetto più recente chiede di aggiornare π-plotter) ed è controllato
  all’apertura (archivi danneggiati, percorsi fuori dall’archivio, limite di dimensione).
- **Escludere punti**: scegli righe nella Tabella dati (*Escludi n righe*) o clicca punti sul grafico (*✕ Escludi
  punti dal grafico…*, di nuovo per riportarne uno). Le righe escluse restano nella tabella (barrate), sono disegnate
  come croci grigie (*esclusi* nella legenda) e restano fuori da ogni analisi — es. un fit lineare tirato da un punto
  anomalo torna alla pendenza vera. Le esclusioni fanno parte dell’elenco delle modifiche della tabella (progetti,
  Annulla).
- **Salvataggio automatico**: il lavoro sullo schermo viene tenuto su disco pochi secondi dopo ogni modifica
  (`~/.piplotter/autosave/`, con una copia dei file di dati); se il browser, il computer o π-plotter si fermano,
  all’avvio successivo viene proposto di recuperarlo. Viene tenuta anche la copia della sessione precedente.
- **Console Python**: una scheda *Python* esegue codice sui dati aperti — `df` (i dati del grafico), `files`, `np`,
  `pd`, `plt`, `run("analisi", …)` per le analisi di π-plotter, `new_table(frame, "nome")` per aprire un risultato
  come tabella (tracciata, modificata, salvata nei progetti). Mostra il testo stampato, il valore dell’ultima riga
  (le tabelle come tabelle) e le figure di Matplotlib; le variabili restano tra un’esecuzione e l’altra. Gira in un
  processo Python a parte: *Ferma* interrompe un’esecuzione che non finisce senza toccare il programma, *Dimentica le
  variabili* ricomincia da capo.
- **Matrici e immagini**: una tabella con le colonne intitolate alla loro x (la prima colonna la y di ogni riga — la
  “matrice XYZ” di molti strumenti) viene riconosciuta come matrice e disegnata come mappa di calore, contorni o
  superficie 3D con assi numerici; le **immagini** (PNG, JPEG, TIFF 8/16 bit, BMP, GIF, WebP) si aprono come matrici di
  intensità, dritte. Nuove analisi in *Matrici e immagini*: **profilo** lungo un segmento cliccato sul grafico (o una
  riga, una colonna), **statistiche di una regione** (media, SD, estremi con posizione, somma, volume, baricentro),
  **smussa e filtra** (gaussiano, mediano, media mobile, piano di fondo, normalizza, spettro FFT 2D) e **trasforma e
  converti** (ritaglia, raggruppa, ricampiona, trasposta, ribalta, ruota, matrice ↔ X, Y, Z, punti sparsi su
  griglia). Nuovo esempio: *Mappa 2D*.
- **Interruzioni d’asse**: in *Assi e tacche*, *＋ Interruzione X / Y sul grafico* (trascinando sul tratto) o
  scritte (`12 – 95; 200 – 300`, anche date) tolgono tratti di un asse: ognuno si riduce a uno stretto spazio segnato
  // sulla cornice, i due lati mantengono la stessa scala e le loro tacche, le curve non vengono unite attraverso
  un’interruzione di x. Curve delle analisi, linee di riferimento, riquadro ingrandito, riquadri di valori, zoom e
  punti cliccati sul grafico seguono l’asse interrotto; salvate con il grafico e nei progetti.
- **Matrice di correlazione in un layout**: una figura *Correlazione* tra i pannelli di *＋ Layout* bloccava
  tutto il layout con «'SubFigure' object has no attribute 'get_size_inches'»; ora viene disegnata (come i
  riquadri di valori impilati in un pannello). Un test disegna ogni tipo di grafico come pannello.
- **Statistica**: *Confronto tra gruppi* aggiunge il test di **Friedman** (gli stessi soggetti in tre o più
  condizioni) e sceglie i confronti a coppie adatti al test — Tukey HSD dopo l’ANOVA, **Games–Howell** dopo l’ANOVA di
  Welch, **Dunn** (corretto con Holm) dopo Kruskal–Wallis, coppie di Wilcoxon (Holm) dopo Friedman. Nuove analisi:
  **Tabella di contingenza** (χ² di indipendenza, test esatto di Fisher e odds ratio per 2×2, V di Cramér, residui
  corretti; da due colonne di categorie o da conteggi), **Componenti principali (PCA)** (varianza spiegata, loadings,
  grafico degli score colorato per gruppo), **Analisi dei cluster** (k-means o Ward, numero di cluster scelto dalla
  silhouette, ogni riga con il suo cluster) e **Sopravvivenza** (curve di Kaplan–Meier con bande al 95 %, sopravvivenza
  mediana, test log-rank). Il pannello Analisi suggerisce PCA e cluster per tabelle con molte colonne numeriche.
- **Strumenti sui segnali**: *Interpolazione e ricampionamento* (lineare, spline cubica, PCHIP, Akima, spline di
  smoothing; su griglia regolare, un passo, le x di un altro file o valori scritti), *Filtro in frequenza*
  (passa-basso, passa-alto, passa-banda, elimina-banda; Butterworth a fase nulla o taglio ideale nella FFT),
  *Convoluzione e deconvoluzione* (nucleo gaussiano, lorentziano, rettangolare, esponenziale; Wiener, Richardson–Lucy)
  e *Operazioni tra due curve* (A − B, A + B, A × B, A ÷ B, A − k·B con k adattato, anche tra file con x diverse).
  Ognuno dà una nuova curva su una copia del grafico e come dati.
- **Composizioni di più figure**: *＋ Composizione* riunisce la figura e le sue copie / grafici dei risultati — ognuno
  con i suoi dati, tipo, analisi, riquadro ingrandito e linee di riferimento — in un’unica figura con lettere (a),
  (b)…; figure incluse, colonne e lettere si scelgono in *Composizione di figure*; segue le modifiche alle sue figure,
  si esporta come immagine, PDF, SVG o EPS e si salva nei progetti.
- **Riquadro ingrandito**: una regione del grafico ingrandita in un riquadro dentro gli assi — scelta trascinando un
  rettangolo sul grafico o scritta, in un angolo, con linee verso la regione; stesse serie, colori, curve delle analisi
  e linee di riferimento.
- **Linee e bande di riferimento**: linee verticali od orizzontali a un valore e bande ombreggiate su un intervallo,
  posizionate con un clic sul grafico o scritte, con etichetta (trascinabile, riscrivibile), colore e tipo di linea;
  anche su assi di date e in ogni pannello; si salvano con il grafico e nei progetti.
- **I punti di ancoraggio cliccati su un istogramma funzionano**: *Linea di base*, *Ricerca dei picchi*, *Fit dei
  picchi*, *Integrale* e *Filtro* lavorano ora sull’istogramma sullo schermo (i suoi intervalli, conteggi o densità)
  invece che sui valori della colonna in ordine di riga, così i punti scelti sul grafico, i picchi trovati e le curve
  disegnate condividono gli assi del grafico (prima i punti cliccati — valore, densità — non corrispondevano al segnale
  analizzato e la linea di base risultava sbagliata).
- **Valori nel grafico da qualsiasi analisi**: sotto ogni risultato, **＋ Valori nel grafico…** permette di spuntarne
  i numeri (parametri adattati con errori, R², una media con il suo errore standard, statistiche dei test, righe delle
  sue tabelle) e scriverli in un riquadro sul grafico sullo schermo; il riquadro si trascina, si riscrive, si ricolora,
  si nasconde o si toglie in *Sovrapposizioni*, e si salva con il grafico e nei progetti.
- **Analisi in serie**: con più file caricati, **Esegui su tutti i n file** esegue l’analisi scelta, con le
  impostazioni del modulo, su ogni file e dà una tabella con una riga per file (es. i parametri di un fit con gli
  errori, R²); le colonne X e Y seguono ogni file; i file su cui non riesce sono elencati a parte con il motivo. La
  tabella si apre come grafico (il primo numero in funzione del file) e si salva nei progetti, ricostruita dai file.
- **Scrivere velocemente nella Tabella dati** non perde più un valore: la cella in cui si scrive mentre il valore
  precedente viene ancora salvato resta aperta quando la tabella viene ridisegnata.
- **Fit globale di più curve**: un modello su tutte le curve del grafico (le sue colonne Y e gli altri file disegnati
  con esso) insieme, con **parametri condivisi** — es. una sola vita media τ per decadimenti a più temperature,
  adattata su tutti i dati, con un errore più piccolo — o solo da alcune curve (`tau[1,2], tau[3-5]`), parametri
  **fissi** (`C=0`), pesi dalle colonne di errore Y (1/σ², con χ²_red), e gli altri propri di ogni curva. Senza parametri condivisi è
  un **fit in serie** (gli stessi numeri del fit di ogni curva da sola). Una tabella **Riepilogo dei fit** dà una riga
  per curva (parametri ± errori, R², RMSE); ogni curva ha la sua linea su una copia del grafico e i valori condivisi un
  riquadro nel grafico. Suggerito dal riquadro Analisi quando il grafico ha più di una curva. Per chi scrive plugin:
  `ctx.files` elenca i file del grafico con le loro colonne.
- **Le analisi seguono i dati**: dopo una modifica della tabella (un valore, un incolla, esclusioni, Annulla) le
  analisi sulle copie del grafico, i grafici dei risultati e i numeri del riquadro sono rieseguiti da soli con le
  stesse impostazioni, mantenendo colori e posizione dei riquadri dei valori.
- **Copie personalizzate rimaste indietro**: una copia fatta con *Personalizza…* sostituisce l’analisi inclusa; quando
  un aggiornamento cambia quella inclusa, l’elenco ora dice *tua copia — quella incorporata è più nuova*. Le nuove copie
  registrano la versione da cui provengono. (Una copia di *Fit di curve* del 6 ottobre teneva fuori portata le
  correzioni di questa versione.)
- Per gli sviluppatori: lo script della pagina `app.js` (2 800 righe) è diviso in script ordinati (`core`, `install`,
  `controls`, `figure`, `data`, `export`, `modules`, `app`) con lo stesso codice; **test di fumo nel browser**
  (`tests/test_ui.py`, Playwright con il Chrome di sistema, saltati se manca) percorrono i cammini principali.
- Manuale (inglese e italiano): nuovo paragrafo nella sezione sull’assegnazione IR; le sue immagini mostrano ancora la tabella com’era.
  Nuova frase in *2.4 Più file insieme*; nuovi paragrafi sulla tabella modificabile (2.3), sui suggerimenti (5.1) e
  sulla gaussiana sopra l’istogramma con i valori nel grafico (5.7). PLUGINS.md: `note=` e `'suits'`.

---

# π-plotter 0.2.2

**The corrected spectrum on its own, and transmittance divided by its baseline.**
*Italiano più sotto.*

## What's new
- *Baseline* no longer draws the corrected signal over the original one (it looked like the curve had split in
  two). **Plot the result** opens the **corrected spectrum alone**, with the corrected baseline as a dotted line.
- **Also show the spectrum before the correction, with its baseline** (off by default) draws, on a copy of the
  figure, the original spectrum, its baseline and anchor points, and the corrected spectrum, to compare them.
- **Correction**: transmittance (or reflectance) is now **divided** by its baseline, T / T₀ × 100, the standard
  correction: the corrected spectrum stays in %, flat at 100 % between the bands, which keep their depth. Other
  signals have the baseline subtracted (flat at 0). *Subtract* or *divide* can be forced.
- Manual: the baseline section explains both views and the correction, with new pictures.

## Italiano
- *Linea di base* non sovrappone più il segnale corretto a quello originale (sembrava che la curva si sdoppiasse):
  **Traccia il risultato** apre **solo lo spettro corretto**, con la linea di base corretta punteggiata.
- **Mostra anche lo spettro prima della correzione** (facoltativo) li disegna insieme su una copia della figura.
- **Correzione**: la trasmittanza ora è **divisa** per la linea di base (T / T₀ × 100) e resta in %, piatta a 100 %;
  gli altri segnali sono sottratti (piatti a 0). Si può forzare *sottrai* o *dividi*.
- Manuale aggiornato con le nuove immagini.

---

# π-plotter 0.2.1

**A baseline that stays flat: straight line under the signal, dips handled, clicked points kept where clicked.**
*Italiano più sotto.*

## What's new
- **New default baseline: a straight line under the signal** (*Baseline*, *Peak finding*, *Peak fit*). Points higher
  than the line by more than three times the noise — the peaks — do not pull it up (asymmetric truncated quadratic
  cost, Mazet et al. 2005), so where the signal has no peaks the corrected signal is flat at zero. **Shape** 0 gives
  a flat level, 1 a straight line, 2–6 a gently curved polynomial. arPLS, AsLS, SNIP and rubber band stay available
  for curved backgrounds.
- **Peaks pointing down** (transmittance, dips): every automatic method now puts the baseline **above** them, along
  the top of the spectrum. Before, it was drawn under the signal and sank into the bands (the example in the manual
  showed it). *The peaks point* is recognised from the signal, or chosen (up / down). *Peak finding* with *Find
  minima* uses it too.
- **Clicked anchor points keep their y.** Before, a click kept only x and the height was read from the signal, so a
  point clicked next to a spike (or before the first point) jumped to the spike. Now every click writes `x y` and
  the point stays where it was clicked; a point written with x alone still takes the height of the signal.
- The results say which way the peaks point and warn when more than 5 % of the points lie on the wrong side of the
  baseline. SNIP's default window is wider (1/6 of the range), so it no longer cuts broad peaks.
- Manual updated (baseline section, pictures).

## Italiano
- **Nuova linea di base predefinita: una retta sotto il segnale.** I picchi non la sollevano (Mazet et al. 2005): dove
  non ci sono picchi il segnale corretto è piatto a zero. **Forma** 0 = livello piatto, 1 = retta, 2–6 = polinomio.
- **Picchi in giù** (trasmittanza): la linea di base va sopra gli avvallamenti, lungo il bordo superiore dello spettro;
  il verso dei picchi si riconosce dal segnale o si sceglie.
- **I punti cliccati tengono la loro y**: il punto resta dove l’hai cliccato (prima veniva spostato sull’altezza del
  segnale, per esempio su un picco vicino).

---

# π-plotter 0.2.0

**A new name, a signature, and a built-in user manual with pictures.**
*Italiano più sotto.*

## What's new

### The program is now π-plotter
- PyPlotter's name was already in use, so the program is **π-plotter** from now on. The window, the
  terminal banner, the exports and the documents say so; the launchers are `start_piplotter.command`,
  `start_piplotter.bat` and `start_piplotter.py`, the Python package is `piplotter`, and the environment
  variables start with `PIPLOTTER_`.
- Nothing is lost: the first start copies your plugins, your module list and the session token from
  `~/.pyplotter` to `~/.piplotter` (the old folder is left alone); plugins that still say
  `from pyplotter import baselines` keep working; saved style templates and module lists of the old name
  are still read.
- The GitHub repository is now `Gandalf88201/pi-plotter` (GitHub names cannot contain π); the old address
  redirects to it. The folder of the project on disk keeps its name.

### Signature
- **Dr. T. Francese** appears under the name in the top bar (as in MONET), in the *About* window, on the
  welcome page, in the terminal banner and in the manual.

### User manual
- A **Manual** button in the top bar opens the manual in a new tab. It follows the order of the work: open
  data, choose variables and plot, style the figure (size, colours, text, axes, zoom, 3D), analyse
  (fitting, kinetics, baseline and peaks, peak fit, IR assignment, equilibration and correlated errors,
  group tests, relations), export, plugins and modules, troubleshooting. 43 pictures are taken from the
  program itself.
- The text is `manual/MANUAL.md`; the pictures are `manual/img/`. `tools/make_manual_images.py` redraws all
  of them (or just some) after a change of the interface, so the manual can be kept up to date.
- The manual prints cleanly (print / save as PDF from the browser) and follows light and dark mode.

---

## Italiano

### Il programma ora si chiama π-plotter
- Il nome PyPlotter era già in uso: da ora il programma è **π-plotter**. Cambiano i file di avvio
  (`start_piplotter.*`), il pacchetto Python (`piplotter`) e le variabili d'ambiente (`PIPLOTTER_`).
- Non si perde nulla: al primo avvio plugin, elenco dei moduli e token passano da `~/.pyplotter` a
  `~/.piplotter` (la vecchia cartella resta com'è); i plugin che importano `pyplotter` continuano a
  funzionare, e i modelli di stile e gli elenchi di moduli salvati col vecchio nome si leggono ancora.

### Firma
- **Dr. T. Francese** compare sotto il nome nella barra in alto (come in MONET), nella finestra
  *Informazioni*, nella pagina di benvenuto, nel terminale e nel manuale.

### Manuale d'uso
- Il pulsante **Manuale** apre il manuale (in inglese) in una nuova scheda: dall'apertura dei dati
  all'esportazione, passando per stile, zoom, 3D, fit, cinetica, linea di base e picchi, assegnazione IR,
  errori di dati correlati, test tra gruppi, plugin e moduli. Il testo è `manual/MANUAL.md` e le immagini
  si rigenerano con `tools/make_manual_images.py`.

---

# π-plotter 0.1.4

**Modules from PyPI that are checked for real, with an icon for their functions — and IR peak assignment.**
*Italiano più sotto.*

## What's new

### IR peak assignment
- A new analysis, **IR peak assignment** (*Analysis › Signal*), for mid-IR spectra in absorbance or
  transmittance (recognised from the column name and the shape), against cm⁻¹, µm or nm.
- It finds the peaks above the baseline and lists, for each, the **candidate groups** from a table of
  **111 characteristic bands**:
  - organic groups (O–H, N–H, C–H, C=O of esters, acids, ketones, aldehydes, amides…, C–O, aromatic and
    alkene bands, nitro, nitrile and more);
  - inorganic anions and minerals for materials and conservation science: carbonates, sulfates, nitrates,
    phosphates, silicates and quartz, clays, metal oxalates, carboxylates and metal soaps, Prussian blue;
  - water, and atmospheric CO₂ flagged as an artefact.
- Candidates are ranked by how narrow the range is, how well intensity and width match, and by the
  **companion bands** a group needs: an ester C–O only with an ester C=O, an aldehyde only with its
  C–H doublet, an aryl ether only with an aromatic ring, carbonate bends only with a strong carbonate
  band, organic groups only with C–H bands.
- Each peak gets a **confidence** (high, medium, low). The figure shows “1738 C=O” above the peaks,
  or “860 ?” when uncertain. A table lists the **groups that explain the most peaks**, and notes say
  what missing bands rule out (no strong band at 1850–1650 cm⁻¹: no C=O).
- Groups with S, P, Si or halogens are included on request: their broad ranges fit almost any peak.
- They are candidates, not proofs. The table (`BANDS` in `ir_assign.py`, editable with *Customise*)
  holds standard values compiled from the references listed in REFERENCES.md.
- *Examples › IR spectrum*: a synthetic spectrum to try it on.

### Your modules from PyPI
- **Deeper import check.** Each module you added is imported with its submodules. A package whose
  `import` works but whose working parts fail is shown as **cannot be used** (red), e.g. uvvispy 0.1.1
  with setuptools 84 (`No module named 'pkg_resources'`). When only a few parts fail, usually optional
  ones, it **works in part** (amber). The failing parts are listed, grouped by cause.
- **An install that cannot be used is undone.** Right after installing, the module is checked. If it
  cannot be used, the packages it added are removed and the ones it upgraded go back to their
  versions; the environment stays as it was and the reason is shown.
- **Integrations.** A module does something in π-plotter through the plugins that list it in
  `requires`.
  - A module that no plugin uses says so, with **Create integration**: a first, working analysis that
    uses it, opened in the editor.
  - A module that imports and is used gets **its own icon at the end of the bar of plot types**. The
    icon lists its functions; choosing one opens it in *Analysis*, ready for the open data.
  - Analyses that import a part of a module that fails are disabled, with the reason.

## Changes in behaviour
- Modules you added that showed “import OK” may now show *cannot be used* or *works in part*: they are
  checked again, more strictly, at the next start.
- The red badge on *Modules* and the line at the top of the Modules window count your modules too.
- Installing a module that cannot be used now leaves nothing behind.

## Updating
Download the source of this release and replace the old folder. Your settings and plugins in
`~/.piplotter/` are kept. Restart π-plotter after updating.

---

## Italiano

**Moduli da PyPI controllati davvero, con un’icona per le loro funzioni — e l’assegnazione dei picchi IR.**

### Novità
- **Assegnazione dei picchi IR** (*Analisi › Segnale*), per spettri IR medi in assorbanza o trasmittanza,
  in cm⁻¹, µm o nm:
  - trova i picchi ed elenca per ognuno i **gruppi candidati** da una tabella di **111 bande
    caratteristiche**: gruppi organici, anioni inorganici e minerali (carbonati, solfati, nitrati,
    fosfati, silicati e quarzo, argille, ossalati, saponi metallici, blu di Prussia), acqua e CO₂
    atmosferica come artefatto;
  - i candidati sono ordinati per intervallo, intensità, larghezza e **bande compagne** (il C–O di un
    estere solo con il suo C=O, un’aldeide solo con il doppietto C–H, i gruppi organici solo con bande C–H);
  - ogni picco ha un’**affidabilità**; il grafico mostra «1738 C=O» sopra i picchi, o «860 ?» se
    incerto; una tabella elenca i **gruppi che spiegano più picchi**;
  - i gruppi con S, P, Si o alogeni si includono su richiesta;
  - sono candidati, non prove: la tabella (`BANDS` in `ir_assign.py`, modificabile con *Personalizza*)
    contiene valori standard dai riferimenti di REFERENCES.md;
  - *Esempi › Spettro IR* per provarla.
- **I tuoi moduli da PyPI:**
  - **controllo più severo**: ogni modulo viene importato con i suoi sottomoduli; se le parti che fanno
    il lavoro non si importano è **non utilizzabile** (rosso), se ne falliscono poche **funziona in
    parte** (arancione); le parti che falliscono sono elencate per causa;
  - **un’installazione non utilizzabile viene annullata**: i pacchetti aggiunti vengono tolti e quelli
    aggiornati tornano alla versione precedente;
  - **integrazioni**: un modulo che nessun plugin usa lo dice, con **Crea integrazione**; un modulo
    usato ha **la sua icona in fondo alla barra dei tipi di grafico**, con l’elenco delle sue funzioni;
    le analisi che usano una parte rotta sono disattivate.

### Cambiamenti di comportamento
- Moduli che risultavano «import OK» possono ora risultare *non utilizzabili* o *funziona in parte*.
- Il contatore rosso su *Moduli* conta anche i tuoi moduli.

### Aggiornare
Sostituisci la cartella con quella di questa versione e riavvia π-plotter. Impostazioni e plugin in
`~/.piplotter/` restano.

Licenza MIT · © 2026 Tommaso Francese

---

# π-plotter 0.1.3

**Zoom, move and rewrite on the figure itself — and peak labels that never overlap.**
*Italiano più sotto.*

## What's new

### Zoom
- **Drag a box** on the axes: its corners become the axis limits (the X/Y min/max fields of the Axes
  panel) and the figure is drawn again with ticks for the new range. Works on every plot with axes: lines,
  scatter, bars, box and violin plots, histograms, heat maps, contours, hexbin…
- A **thin box** zooms one axis only. Zoomed on x alone, **y follows the data in that range**: one small
  band of a spectrum fills the plot.
- The **mouse wheel** zooms around the pointer (Shift + wheel: x only). On **polar** figures it zooms the
  radius, on **3D** figures the three ranges; what falls outside a 3D box is clipped.
- *↶ Previous zoom*, *⤢ Whole figure* or a double-click on the plot go back. Pie charts and pair plots
  have no zoom.

### Move and rewrite every text
- **Drag** titles, axis labels (z too), the colour-bar label, the legend, pie slice names and shares,
  pair-plot labels and value labels, on every kind of plot.
- **Double-click a text to rewrite it.** Formulas go between `$…$`, e.g. `cm$^{-1}$`, `$\mu$g`,
  `H$_2$O`. Titles and axis labels are written in their fields of the Text panel; the legend's title in
  its own; the other texts are kept with the figure.
- *Original text* and *Original position* undo one text; *↺ Texts back in place* moves them all back.
- What you move and rewrite is kept in every export (PNG, TIFF, PDF, SVG, EPS, Python script) and in
  templates.

### Peak labels
- Labels that would cover another label, a curve or the legend move up or aside, joined to their peak by
  a thin **leader line**.
- The y axis grows to make room above the tallest peak, unless you fixed that limit.
- Labels are placed in points, so the preview and the export at any DPI match.

### 3D figures
- **Drag a 3D figure to rotate it**: a light copy of the data turns smoothly in the page, with
  Matplotlib's own projection. On release the angles are kept and the figure is drawn again.
  Double-click restores the default view.

### Fixes
- Setting the Y limits of a heat map no longer turns it upside down.

## Changes in behaviour
- With **only the X limits** set (by zoom or in the Axes panel), the Y axis now spans the data in that
  range instead of all the data.
- Peak labels may sit beside their peak, with a leader line, and the y axis may be taller to make room for
  them.

## Updating
Download the source of this release and replace the old folder. Your settings and plugins in
`~/.piplotter/` are kept. Restart π-plotter after updating.

---

## Italiano

**Zoom, spostamento e modifica dei testi direttamente sulla figura — e etichette dei picchi che non si
sovrappongono.**

### Novità
- **Zoom:**
  - trascina un riquadro sugli assi: diventa i limiti degli assi e la figura viene ridisegnata con le
    tacche del nuovo intervallo, su ogni grafico con assi;
  - un riquadro sottile ingrandisce un solo asse; ingrandendo solo x, **y segue i dati visibili**;
  - la **rotella** ingrandisce attorno al puntatore (Maiusc: solo x), nei grafici polari il raggio, nei
    3D i tre assi;
  - *↶ Zoom precedente*, *⤢ Figura intera* o doppio clic sul grafico per tornare indietro.
- **Testi:** titoli, etichette degli assi, barra dei colori, legenda, fette della torta, etichette del
  grafico a coppie e valori dei picchi si **spostano trascinandoli** e si **riscrivono con un doppio
  clic** (formule tra `$…$`). Restano in ogni esportazione; *Testo originale*, *Posizione originale* e
  *↺ Testi al loro posto* li ripristinano.
- **Etichette dei picchi** senza sovrapposizioni: si spostano in alto o di lato con una sottile linea di
  richiamo, e l’asse y si allunga per farle stare.
- **Grafici 3D:** trascina la figura per ruotarla; doppio clic per la vista predefinita.
- **Correzione:** i limiti Y non capovolgono più una mappa di calore.

### Cambiamenti di comportamento
- Con **solo i limiti X** impostati, l’asse Y copre i dati di quell’intervallo e non più tutti i dati.
- Le etichette dei picchi possono stare accanto al picco, con una linea di richiamo.

### Aggiornare
Sostituisci la cartella con quella di questa versione e riavvia π-plotter. Impostazioni e plugin in
`~/.piplotter/` restano.

Licenza MIT · © 2026 Tommaso Francese

---

# π-plotter 0.1.2

**3D figures, JCAMP-DX spectra and modules of your choice from PyPI.**
*Italiano più sotto.*

## What's new

### 3D figures
- **3D surface** z(x, y) from X, Y, Z columns: a grid, or scattered points (triangulated). Optionally a
  wire frame only. Colour map, colour bar and colour limits as for contour plots.
- **3D scatter** of X, Y, Z, one colour per series or group, or the points joined by a 3D line.
- **Waterfall** of spectra: each Y column is a curve at its own depth, given by the column name when it
  is a number (a time, a temperature) or by its position.
- View elevation and azimuth, Z limits and a Z label. Interactive HTML export with rotatable 3D (Plotly).

### Files
- **JCAMP-DX** spectra (`.jdx`, `.dx`), plain or compressed (AFFN, PAC, SQZ, DIF, DUP), as exported by
  instruments and the NIST WebBook. A file whose point count does not match its header is refused.

### Your modules from PyPI
- *Modules › Your modules*: type the name of any package on PyPI and press *Check*. pip lists what it
  would install, nothing is changed yet, and every package is shown with its **licence**.
  - Open-source (OSI-approved) packages install normally.
  - A licence that is not OSI-approved, proprietary or not recognised is marked. *Install* stays
    disabled until you tick *“I have read the licence terms…”*.
- Only plain package names are accepted, and the version shown is the version installed.
- Each module you added is listed with:
  - its licence and the packages installed with it;
  - a reference to cite, added to the results of analyses that use it;
  - an *Uninstall* button.
- They are recorded in `~/.piplotter/user-modules.json`. In a new environment they appear as *not
  installed*, with *Install again*.
- These are third-party code that π-plotter does not check: install only what you trust.

---

## Italiano

- **Grafici 3D:**
  - superficie z(x, y), da una griglia o da punti sparsi, anche solo come reticolo;
  - dispersione o linea 3D;
  - **cascata** di spettri: una curva per colonna, alla profondità data dal nome della colonna;
  - angoli di vista, limiti e etichetta Z, esportazione HTML interattiva.
- **JCAMP-DX** (`.jdx`, `.dx`), anche compressi.
- **I tuoi moduli da PyPI** (*Moduli › I tuoi moduli*):
  - scrivi il nome di un pacchetto e premi *Controlla*: vedi il pacchetto e ogni dipendenza con la sua
    licenza;
  - una licenza non approvata OSI, proprietaria o non riconosciuta richiede la tua conferma esplicita;
  - per ogni modulo: riferimento da citare e *Disinstalla*;
  - dopo la perdita dell’ambiente, *Installa di nuovo*.
  - Sono codice di terze parti non controllato da π-plotter.

Licenza MIT · © 2026 Tommaso Francese

---

# π-plotter 0.1.1

**Baseline first, then the analysis** — and tables with tens of thousands of columns.
*Italiano più sotto.*

## What's new

### Baseline of spectra and signals
- A new **Baseline** analysis (*Analysis › Signal*). **Click anchor points on the figure** where the signal
  lies on its baseline (a readout shows x and y under the cursor), or type them. They are joined by
  straight lines or by a smooth monotone curve (PCHIP). Automatic methods are also available: arPLS,
  asymmetric least squares, SNIP and rubber band.
- The baseline, the anchor points and the corrected signal are drawn on a copy of the figure. A
  warning appears when more than 5 % of the points fall under the baseline.
- **Peak finding**, **Peak fit** and **Integral** offer the baseline you defined, already selected:
  - heights, FWHM and areas are measured above it;
  - each peak's area runs between the minima that separate it from its neighbours (perpendicular drop);
  - an x range can be chosen.
- **Peak fit** keeps every peak inside its own region (height ≥ 0, centre between its neighbours). The
  joint fit of many overlapping peaks now converges. When it doesn't, the message says what to change.
- **Curve fitting** has a new **Limits** field (e.g. `a=0..inf, tau=1..100`).

### Wide tables
- Every list of columns has **All / None** and a filter. The filter also takes ranges: of numeric names
  (`19600-19840`) or of positions (`#1-500`). **Shift+click** ticks a whole block.
- Opening a 20 000-column table takes well under a second of analysis instead of about 45 s.
- A **heat map** draws all the columns, anti-aliased, so no column is skipped. A **correlation matrix**
  takes up to 2 000 columns. Beyond these limits π-plotter explains why and suggests a block or a heat map.

### Figures
- Analysis layers (e.g. **peak markers**) have their own **marker shape and size** in *Overlays*.
- The automatic legend is left out when it does not fit in the axes. One curve per fitted peak no
  longer adds a legend entry.
- Matrix tick labels fit the axes. Messages about figures that cannot be drawn follow the interface
  language.

### Fixes
- SQLite files are closed after reading. Before, they stayed open, which locks the file on Windows.

## Changes in behaviour
- **Peak finding:** areas are now measured above the chosen baseline (automatic arPLS by default). They
  used to be measured above a straight line under each peak, which could reach a distant minimum. Areas
  of overlapping peaks therefore differ from 0.1.0; they are now consistent.
- **Peak fit:** the default baseline is arPLS, subtracted before the fit. The straight line or constant
  fitted together with the peaks is still available. Up to 20 peaks are fitted by default.
- **Integral:** “Subtract the straight baseline between the ends” is now the *Baseline* choice
  *straight line between the ends of the range*.

## Updating
Download the source of this release and replace the old folder. Your settings and plugins in
`~/.piplotter/` are kept. A **customised copy** of a built-in analysis stays as you wrote it, so it does
not get these changes. To use the new version, disable your copy in the plugin editor.

---

## Italiano

**Prima la linea di base, poi l’analisi** — e tabelle con decine di migliaia di colonne.

### Novità
- **Linea di base** (*Analisi › Segnale*):
  - **clicca i punti di ancoraggio sulla figura** (o scrivili), uniti da segmenti o da una curva liscia;
  - oppure scegli un metodo automatico: arPLS, minimi quadrati asimmetrici, SNIP o elastico;
  - linea, punti e segnale corretto compaiono su una copia della figura, con un avviso se la linea è
    troppo alta.
- **Ricerca dei picchi**, **Fit dei picchi** e **Integrale** propongono la linea già definita:
  - altezze, FWHM e aree sono misurate sopra di essa;
  - l’area di ogni picco va dai minimi che lo separano dai vicini;
  - si può scegliere un intervallo di x.
- Il **fit dei picchi** tiene ogni picco nella sua regione e converge anche con molti picchi
  sovrapposti. *Fit di curve* ha il nuovo campo **Limiti**.
- **Tabelle larghe:**
  - *Tutte* / *Nessuna*, filtro con intervalli (`19600-19840`, `#1-500`) e Maiusc+clic per i blocchi;
  - apertura di 20 000 colonne in meno di un secondo di analisi;
  - mappa di calore di tutte le colonne, correlazione fino a 2000 colonne.
- **Marcatori dedicati** (forma e dimensione) per i livelli delle analisi, come i picchi.
- La legenda automatica si omette se non sta negli assi.
- I file SQLite vengono chiusi dopo la lettura.

### Cambiamenti di comportamento
- **Ricerca dei picchi:** aree sopra la linea di base scelta (arPLS automatica di default). Le aree di
  picchi sovrapposti cambiano rispetto alla 0.1.0.
- **Fit dei picchi:** linea di base arPLS sottratta di default; fino a 20 picchi.
- **Integrale:** la retta tra gli estremi è ora una scelta di *Linea di base*.

### Aggiornare
Sostituisci la cartella con quella di questa versione. Impostazioni e plugin in `~/.piplotter/`
restano. Una **copia personalizzata** di un’analisi inclusa non riceve queste modifiche.

Licenza MIT · © 2026 Tommaso Francese
