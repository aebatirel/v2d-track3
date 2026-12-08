"""GC5 post-hoc diagnostics (LABELLED, after the frozen verdicts; not tests, nothing adopted). On HOGraspNet's
annotated hands (as gc5_hog.py run, 10 mm, same frame selection):
  (1) per frame, the most-opposed angle between the thumb's push direction and any touching finger's (frame_label's
      d vectors: the mean outward normal of a part's contact vertices), and the palm's most-opposed digit angle;
      medians per Feix class (over trials of the trial median);
  (2) the frozen rules with OPP_DEG swept (frame_label unchanged otherwise): kappa4 and power-vs-not kappa per angle;
  (3) the same push-direction angle when a part's direction is the mean normal of only its K nearest vertices
      (a hypothesis: the 10 mm contact set includes the finger's sides).
Aggregates only. Usage: gc5_posthoc.py LABELING_DIR OBJ_DIR MANO_RIGHT.pkl MANO_AUX.npz FEIX_CSV OUT.json"""
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import gc_classify as gcc  # noqa: E402
import gc5_hog as g  # noqa: E402

LAB, OBJ, PKL, AUX, CSV, OUT = sys.argv[1:7]
CM_, FING = 0.010, gcc.FING
tax = {int(r['feix_id']): r for r in csv.DictReader(open(CSV))}
m = g.load_mano(PKL); aux = np.load(AUX); P = gcc.vertex_parts(aux); F = aux['faces_right'].astype(int)


def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b); cats = sorted(set(a) | set(b)); po = float(np.mean(a == b))
    pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return round((po - pe) / (1 - pe), 3)


def dirs(V, s, k=None):
    c = np.abs(s) <= CM_; n = gcc.normals(V, F); d = {}
    for p in ('palm', 'thumb') + FING:
        idx = P[p][c[P[p]]]
        if len(idx) >= gcc.MIN_VERTS:
            if k:
                idx = idx[np.argsort(np.abs(s[idx]))[:k]]
            v = n[idx].mean(0); d[p] = v / (np.linalg.norm(v) + 1e-12)
    return d


def ang(u, v):
    return float(np.degrees(np.arccos(np.clip(u @ v, -1, 1))))


def best(d, a, others):
    x = [ang(d[a], d[o]) for o in others if a in d and o in d]
    return max(x) if x else None


cache = {}; T = []
for seq, td, oid in g.trials(LAB):
    scan = g.get_scan(cache, OBJ, oid); fr = []
    for f in g.frames(td):
        d = g.load(f); V, J, _ = g.hand_world(m, d); s = g.sd_frame(scan, d, V)
        if (np.abs(s) <= CM_).sum() >= 3:
            fr.append((V, J, s))
    T.append((seq, int(seq.split('_')[-1]), fr))
R = {'note': 'post-hoc, labelled; not tests'}
# (1) and (3)
per = defaultdict(lambda: defaultdict(list))
for seq, fx, fr in T:
    tf, tp, tk = [], [], []
    for V, J, s in fr:
        d = dirs(V, s); dk = dirs(V, s, k=20)
        tf.append(best(d, 'thumb', FING)); tp.append(best(d, 'palm', ('thumb',) + FING)); tk.append(best(dk, 'thumb', FING))
    for key, x in (('thumb_finger_deg', tf), ('palm_digit_deg', tp), ('thumb_finger_deg_nearest20', tk)):
        x = [v for v in x if v is not None]
        per[fx][key].append(float(np.median(x)) if x else None)
    xs = [v for v in tf if v is not None]
    per[fx]['share_ge110'].append(float(np.mean([v >= 110 for v in xs])) if xs else None)
    per[fx]['share_ge90'].append(float(np.mean([v >= 90 for v in xs])) if xs else None)


def md(x):
    x = [v for v in x if v is not None]
    return round(float(np.median(x)), 2) if x else None


R['by_feix'] = {f"{fx} {tax[fx]['name']} ({tax[fx]['power_class']}, {tax[fx]['opposition']})": dict(
    n_trials=len(v['thumb_finger_deg']), **{k: md(x) for k, x in v.items()}) for fx, v in sorted(per.items())}
byc = defaultdict(lambda: defaultdict(list))
for fx, v in per.items():
    for k, x in v.items():
        byc[tax[fx]['power_class'].lower()][k] += x
R['by_class'] = {c: {k: md(x) for k, x in v.items()} for c, v in byc.items()}
# (2) OPP_DEG sweep, frozen frame_label otherwise
lab = [tax[fx]['power_class'].lower() for _, fx, _ in T]
R['opp_deg_sweep'] = {}
for deg in (70, 80, 90, 100, 110):
    gcc.OPP_DEG = deg; rule = []
    for seq, fx, fr in T:
        L = [gcc.frame_label(V, J, s, F, P, 'r', CM_) for V, J, s in fr]
        cc = Counter(x[0] for x in L)
        rule.append(max(gcc.ORDER, key=lambda c: (cc.get(c, 0), -gcc.ORDER.index(c))) if L else 'other')
    R['opp_deg_sweep'][deg] = dict(kappa4=kappa(rule, lab), kappa_power=kappa([r == 'power' for r in rule], [x == 'power' for x in lab]),
                                   rule_coarse=dict(Counter(rule)),
                                   confusion={f'{x}|{y}': n for (x, y), n in sorted(Counter(zip(rule, lab)).items())})
gcc.OPP_DEG = 110.0
json.dump(R, open(OUT, 'w'), indent=1)
print(json.dumps({k: v for k, v in R.items() if k != 'by_feix'}, indent=1))
