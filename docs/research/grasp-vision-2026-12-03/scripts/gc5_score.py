"""GC5 scoring (stepGC5_prereg.md, frozen before the run): the frozen rules on HOGraspNet's annotated hands
(gc5_hog.py run output) against the dataset's Feix grasp labels (the class id in the sequence name), mapped to the
coarse class, opposition, thumb and 17-cell prototype by feix_taxonomy.csv. Unit: trial. Aggregates only.
  H-GC5:  kappa(rule coarse4 at 10 mm, label coarse) >= 0.40 -> not falsified. A trial with no selected frame counts as
          'other'. 95 % CI: cluster bootstrap over sequences (2000 resamples, seed 0).
  H-GC5b: label-precision trials: median over trials of mean(index_prox, middle_prox) contact share (10 mm) < 0.80 ->
          not falsified (GC's fitted hands: 0.93 on precision holds).
  Descriptive: power vs not kappa; confusion; rule coarse per Feix class; 17-cell, opposition and thumb agreement; part
  contact shares by label class; palm contact share AUROC (power vs not); 6 / 14 mm and contact-map variants.
Usage: gc5_score.py GC5_OUT.json FEIX_CSV OUT.json"""
import csv
import json
import sys
from collections import Counter, defaultdict

import numpy as np

RUN, CSV, OUT = sys.argv[1:4]
R = json.load(open(RUN))['trials']
tax = {int(r['feix_id']): r for r in csv.DictReader(open(CSV))}
CL4 = ('power', 'intermediate', 'precision', 'other')


def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if len(a) == 0:
        return None
    cats = sorted(set(a) | set(b)); po = float(np.mean(a == b))
    pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def auroc(pos, neg):
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if not len(pos) or not len(neg):
        return None
    return round(float(np.mean((pos[:, None] > neg[None]) + 0.5 * (pos[:, None] == neg[None]))), 3)


def med(x):
    x = [v for v in x if v is not None]
    return round(float(np.median(x)), 3) if x else None


ids = sorted(R)
feix = {t: int(R[t]['seq'].split('_')[-1]) for t in ids}
seq = {t: R[t]['seq'] for t in ids}
lab = {t: tax[feix[t]]['power_class'].lower() for t in ids}


def rule(t, v='10mm'):
    return R[t][v].get('coarse') or 'other'


def cluster_ci(f, n=2000):
    S = sorted(set(seq.values())); by = defaultdict(list)
    for t in ids:
        by[seq[t]].append(t)
    rng = np.random.default_rng(0); out = []
    for _ in range(n):
        T = [t for s in rng.choice(S, len(S)) for t in by[s]]
        k = f(T)
        if k is not None:
            out.append(k)
    return [round(float(np.percentile(out, 2.5)), 3), round(float(np.percentile(out, 97.5)), 3)]


def k4(T, v='10mm'):
    return kappa([rule(t, v) for t in T], [lab[t] for t in T])


def kp(T, v='10mm'):
    return kappa([rule(t, v) == 'power' for t in T], [lab[t] == 'power' for t in T])


V = {}
k = k4(ids)
V['H-GC5'] = dict(kappa4=k, ci95=cluster_ci(k4), n_trials=len(ids), n_sequences=len(set(seq.values())),
                  accuracy=round(float(np.mean([rule(t) == lab[t] for t in ids])), 3),
                  verdict='not falsified' if k is not None and k >= 0.40 else 'falsified')
prec = [t for t in ids if lab[t] == 'precision']
stat = med([(R[t]['10mm']['touch']['index_prox'] + R[t]['10mm']['touch']['middle_prox']) / 2
            for t in prec if R[t]['10mm'].get('touch')])
V['H-GC5b'] = dict(stat=stat, n=len(prec), gc_fitted_hands=0.93,
                   verdict='not falsified' if stat is not None and stat < 0.80 else 'falsified')
D = {}
D['label_coarse'] = dict(Counter(lab.values()))
D['rule_coarse'] = dict(Counter(rule(t) for t in ids))
D['no_selected_frame'] = sum(R[t]['10mm']['n_frames'] == 0 for t in ids)
D['confusion_rule_vs_label'] = {f'{x}|{y}': n for (x, y), n in sorted(Counter((rule(t), lab[t]) for t in ids).items())}
D['kappa_power'] = dict(kappa=kp(ids), ci95=cluster_ci(kp))
D['majority_baseline_accuracy'] = round(max(Counter(lab.values()).values()) / len(ids), 3)
D['by_feix'] = {f"{f} {tax[f]['name']} ({tax[f]['power_class']}, {tax[f]['opposition']})":
                dict(Counter(rule(t) for t in ids if feix[t] == f)) for f in sorted(set(feix.values()))}
m17 = {t: int(tax[feix[t]]['merged17_id']) for t in ids}
D['cell17_agree'] = dict(n=len(ids), agree=sum(R[t]['10mm'].get('cell') == m17[t] for t in ids))
D['opposition_agree'] = dict(n=len(ids), agree=sum(R[t]['10mm'].get('opposition') == tax[feix[t]]['opposition'].lower()
                                                   for t in ids if R[t]['10mm']['n_frames']))
th = [t for t in ids if tax[feix[t]]['thumb'] in ('Abducted', 'Adducted') and R[t]['10mm']['n_frames']]
D['thumb_agree'] = dict(n=len(th), agree=sum((R[t]['10mm']['thumb_abducted_share'] >= 0.5) == (tax[feix[t]]['thumb'] == 'Abducted')
                                             for t in th))
parts = list(next(R[t]['10mm']['touch'] for t in ids if R[t]['10mm'].get('touch')))
D['touch_by_label'] = {c: {p: med([R[t]['10mm']['touch'][p] for t in ids if lab[t] == c and R[t]['10mm'].get('touch')])
                           for p in parts} for c in ('power', 'intermediate', 'precision')}
pt = {t: R[t]['10mm']['touch']['palm'] for t in ids if R[t]['10mm'].get('touch')}
D['palm_touch_auroc_power_vs_not'] = auroc([pt[t] for t in pt if lab[t] == 'power'], [pt[t] for t in pt if lab[t] != 'power'])
D['frames_per_trial_selected_median'] = med([R[t]['10mm']['n_frames'] for t in ids])
D['variants'] = {v: dict(kappa4=k4(ids, v), kappa_power=kp(ids, v), rule_coarse=dict(Counter(rule(t, v) for t in ids)),
                         prox_precision_stat=med([(R[t][v]['touch']['index_prox'] + R[t][v]['touch']['middle_prox']) / 2
                                                  for t in prec if R[t][v].get('touch')]))
                 for v in ('6mm', '14mm', 'contact_map')}
json.dump(dict(verdicts=V, descriptive=D), open(OUT, 'w'), indent=1)
print(json.dumps(dict(verdicts=V, descriptive={k: v for k, v in D.items() if k != 'by_feix'}), indent=1))
