"""GC scoring (stepGC_prereg.md, frozen with scripts/gc_classify.py before any comparison with labels).
The rule-based Feix classification of OUR fitted hand (gc_classify.py output) against GL's blinded model labels of the
same 47 holds (results/gl-20261207/gl_score.json: pass 1, pass 2, consensus, Hands23). The labels are read only here.
No ground truth.

coarse4 = power / intermediate / precision / other (GL's definition: other = not visible or not prehensile).
H-GC1: Cohen's kappa(classifier coarse4, GL consensus coarse4) on classified holds whose passes agree:
       >= 0.40 -> not falsified, < 0.40 -> falsified; INVALID if fewer than 20 such holds.
H-GC2: the same for power vs not power (precision + intermediate + other).
Descriptive (no verdict): confusion; kappa vs each pass; pass-to-pass kappa as the ceiling; bootstrap 95 % CIs
(2000 resamples of holds, seed 0); clear-view subset; 17-cell agreement (Feix type -> feix_taxonomy.csv merged17_id)
with each pass vs pass-to-pass cell agreement on the same holds; opposition and thumb agreement where both passes
agree; Hands23 (power vs not) against the consensus and against the classifier; the classifier's type distribution;
contact-threshold sensitivity (optional extra classifier outputs, e.g. 6 and 14 mm).
Usage: gc_score.py GC_OUT.json GL_SCORE.json FEIX_CSV OUT.json [SENS_OUT.json ...]"""
import csv
import json
import sys
from collections import Counter

import numpy as np

GC, GL, CSV, OUT = sys.argv[1:5]
SENS = sys.argv[5:]
gc = json.load(open(GC))['holds']; gl = json.load(open(GL))['holds']
cell17 = {int(r['feix_id']): int(r['merged17_id']) for r in csv.DictReader(open(CSV))}
CL4 = ('power', 'intermediate', 'precision', 'other')


def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if len(a) == 0:
        return None
    cats = sorted(set(a) | set(b)); po = float(np.mean(a == b))
    pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def boot(a, b, n=2000):
    a, b = np.asarray(a), np.asarray(b); rng = np.random.default_rng(0); ks = []
    for _ in range(n):
        i = rng.integers(0, len(a), len(a)); k = kappa(a[i], b[i])
        if k is not None:
            ks.append(k)
    return [round(float(np.percentile(ks, 2.5)), 3), round(float(np.percentile(ks, 97.5)), 3)] if ks else None


def pw(x):
    return 'power' if x == 'power' else 'not'


def clear(h):
    return all((h[p] or {}).get('view') == 'clear' for p in ('pass1', 'pass2'))


def score(g):
    have = [k for k in sorted(gl) if k in g and not g[k].get('missing')]
    cons = [k for k in have if gl[k]['consensus'] in CL4]
    a = [g[k]['coarse'] for k in cons]; b = [gl[k]['consensus'] for k in cons]
    return have, cons, a, b


have, cons, a, b = score(gc)
R = dict(n_holds=len(gl), n_classified=len(have), n_consensus=len(cons))
k1 = kappa(a, b); k2 = kappa([pw(x) for x in a], [pw(x) for x in b])
R['H-GC1'] = dict(kappa=k1, ci95=boot(a, b), accuracy=round(float(np.mean(np.array(a) == np.array(b))), 3),
                  verdict='INVALID' if len(cons) < 20 else ('not falsified' if k1 is not None and k1 >= 0.40 else 'falsified'))
R['H-GC2'] = dict(kappa=k2, ci95=boot([pw(x) for x in a], [pw(x) for x in b]),
                  accuracy=round(float(np.mean([pw(x) == pw(y) for x, y in zip(a, b)])), 3),
                  verdict='INVALID' if len(cons) < 20 else ('not falsified' if k2 is not None and k2 >= 0.40 else 'falsified'))
R['confusion_classifier_vs_consensus'] = {f'{x}|{y}': n for (x, y), n in sorted(Counter(zip(a, b)).items())}
R['majority_baseline'] = dict(cls=Counter(b).most_common(1)[0][0], accuracy=round(Counter(b).most_common(1)[0][1] / len(b), 3), kappa=0.0)
R['kappa_vs_pass1'] = kappa([gc[k]['coarse'] for k in have], [gl[k]['coarse1'] for k in have])
R['kappa_vs_pass2'] = kappa([gc[k]['coarse'] for k in have], [gl[k]['coarse2'] for k in have])
R['kappa_pass1_vs_pass2_same_holds'] = kappa([gl[k]['coarse1'] for k in have], [gl[k]['coarse2'] for k in have])
cc = [k for k in cons if clear(gl[k])]
R['clear_view'] = dict(n=len(cc), kappa4=kappa([gc[k]['coarse'] for k in cc], [gl[k]['consensus'] for k in cc]),
                       kappa_power=kappa([pw(gc[k]['coarse']) for k in cc], [pw(gl[k]['consensus']) for k in cc]))


def c17(lab):
    f = (lab or {}).get('feix')
    return cell17.get(int(f)) if isinstance(f, int) or (isinstance(f, str) and f.isdigit()) else None


cells = {}
for p in ('pass1', 'pass2'):
    ks = [k for k in have if c17(gl[k][p]) is not None and gc[k].get('cell') is not None]
    cells[p] = dict(n=len(ks), agree=sum(gc[k]['cell'] == c17(gl[k][p]) for k in ks))
ks = [k for k in have if c17(gl[k]['pass1']) is not None and c17(gl[k]['pass2']) is not None]
cells['pass1_vs_pass2'] = dict(n=len(ks), agree=sum(c17(gl[k]['pass1']) == c17(gl[k]['pass2']) for k in ks))
both = [k for k in ks if gc[k].get('cell') is not None and c17(gl[k]['pass1']) == c17(gl[k]['pass2'])]
cells['vs_agreed_cell'] = dict(n=len(both), agree=sum(gc[k]['cell'] == c17(gl[k]['pass1']) for k in both),
                               pairs={f'{x}|{y}': n for (x, y), n in sorted(Counter((gc[k]['cell'], c17(gl[k]['pass1'])) for k in both).items())})
R['cell17'] = cells
opp = [k for k in have if (gl[k]['pass1'] or {}).get('opposition') and (gl[k]['pass1'] or {}).get('opposition') == (gl[k]['pass2'] or {}).get('opposition')]
R['opposition_where_passes_agree'] = dict(n=len(opp), agree=sum(gc[k]['opposition'] == gl[k]['pass1']['opposition'] for k in opp),
                                          pairs={f'{x}|{y}': n for (x, y), n in sorted(Counter((gc[k]['opposition'], gl[k]['pass1']['opposition']) for k in opp).items())})
th = [k for k in have if (gl[k]['pass1'] or {}).get('thumb') in ('abducted', 'adducted') and gl[k]['pass1']['thumb'] == (gl[k]['pass2'] or {}).get('thumb')]
R['thumb_where_passes_agree'] = dict(n=len(th), agree=sum(('abducted' if gc[k]['thumb_abducted_share'] >= 0.5 else 'adducted') == gl[k]['pass1']['thumb'] for k in th),
                                     pairs={f'{x}|{y}': n for (x, y), n in sorted(Counter((('abducted' if gc[k]['thumb_abducted_share'] >= 0.5 else 'adducted'), gl[k]['pass1']['thumb']) for k in th).items())})
hh = [k for k in cons if gl[k].get('h23')]
R['hands23'] = dict(n=len(hh), kappa_power_h23_vs_consensus=kappa([pw(gl[k]['h23']) for k in hh], [pw(gl[k]['consensus']) for k in hh]),
                    kappa_power_classifier_vs_h23=kappa([pw(gc[k]['coarse']) for k in have if gl[k].get('h23')], [pw(gl[k]['h23']) for k in have if gl[k].get('h23')]))
R['classifier_distribution'] = dict(coarse=dict(Counter(gc[k]['coarse'] for k in have)), cell=dict(Counter(str(gc[k].get('cell')) for k in have)),
                                    opposition=dict(Counter(gc[k]['opposition'] for k in have)))
R['sensitivity'] = {}
for f in SENS:
    g = json.load(open(f)); h2, c2, a2, b2 = score(g['holds'])  # fixed after the first run: was score(g), n 0
    R['sensitivity'][f"{g['args'].get('contact_mm')} mm"] = dict(n=len(c2), kappa4=kappa(a2, b2), kappa_power=kappa([pw(x) for x in a2], [pw(x) for x in b2]),
                                                                 coarse=dict(Counter(x for x in a2)))
R['per_hold'] = {k: dict(object=gl[k]['object'], hand=gl[k]['hand'], consensus=gl[k]['consensus'], coarse1=gl[k]['coarse1'],
                         coarse2=gl[k]['coarse2'], feix1=(gl[k]['pass1'] or {}).get('feix'), feix2=(gl[k]['pass2'] or {}).get('feix'),
                         h23=gl[k].get('h23'), classifier=gc[k].get('coarse'), cell=gc[k].get('cell'), opposition=gc[k].get('opposition'),
                         share=gc[k].get('coarse_share'), missing=bool(gc[k].get('missing')))
                 for k in sorted(gl) if k in gc}
json.dump(R, open(OUT, 'w'), indent=1)
print(json.dumps({k: v for k, v in R.items() if k != 'per_hold'}, indent=1))
