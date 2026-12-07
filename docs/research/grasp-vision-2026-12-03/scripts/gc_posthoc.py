"""GC post-hoc (labelled; written after the H-GC1 / H-GC2 verdicts, which it does not change). Where does the Feix
rule classifier lose grasp type?
  (a) per consensus class, the share of a hold's frames in which each hand part touches OUR object (10 mm), and how
      deep the hand sits inside it (5th percentile of the signed distance per part, negative = inside);
  (b) per consensus class, the share of frames with thumb-finger opposition, palm opposition, proximal finger contact;
  (c) variants of the frozen rules, scored the same way (kappa coarse4 and power vs not against the consensus):
      V1 pad opposition is always precision (drop the proximal-contact power rule);
      V2 power if the palm touches in >= 50 % of frames, else precision (palm presence only; 'other' never output);
      plus AUROC of palm presence (power vs the rest, prehensile consensus).
Inference-side inputs (hand dumps, scratch) + GL labels for scoring only. No ground truth. Scalars only.
Usage: gc_posthoc.py MANO_AUX.npz IDMAP.json GL_SCORE.json DUMP_B DUMP_DEV OUT.txt"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from gc_classify import FING, frame_label, normals, vertex_parts  # noqa: E402,F401

AUX, IDM, GLS, DB, DD, OUT = sys.argv[1:7]
aux = np.load(AUX); P = vertex_parts(aux); F = aux['faces_right'].astype(int)
idm = json.load(open(IDM)); gl = json.load(open(GLS))['holds']
CM = 0.010; PARTS = ('palm', 'thumb') + FING + tuple(f + '_prox' for f in FING)


def kappa(a, b):
    a, b = np.asarray(a), np.asarray(b); cats = sorted(set(a) | set(b))
    po = float(np.mean(a == b)); pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


def auroc(lab, sc):
    lab, sc = np.asarray(lab, bool), np.asarray(sc, float); Pp, N = sc[lab], sc[~lab]
    return None if len(Pp) == 0 or len(N) == 0 else round(float(np.mean([(p > n) + 0.5 * (p == n) for p in Pp for n in N])), 3)


rows = {}
for hid, h in sorted(idm.items()):
    z = np.load(Path(DB if h['src'] == 'B' else DD) / f"hand_ep{h['ep']}_{h['object']}_{h['hand']}_{h['frames'][0]}.npz")
    V, J, S = z['V'], z['J'], z['sd']
    touch = {k: float(np.mean([(np.abs(s[P[k]]) <= CM).sum() >= 3 for s in S])) for k in PARTS}
    depth = {k: round(float(np.percentile(S[:, P[k]], 5)) * 1000, 1) for k in ('palm', 'thumb', 'index', 'index_prox', 'middle_prox')}
    L = [frame_label(v, j, s, F, P, h['hand'], CM) for v, j, s in zip(V, J, S)]
    rows[hid] = dict(cons=gl[hid]['consensus'], touch=touch, depth=depth,
                     opp=Counter(x[1] for x in L), n=len(L), lab=Counter(x[0] for x in L))
out = []
cls = ('power', 'precision', 'intermediate', 'other')
out.append('(a) median share of frames a part touches (10 mm), by consensus class:')
for c in cls:
    R = [r for r in rows.values() if r['cons'] == c]
    if R:
        out.append(f"  {c:12s} n {len(R):2d}: " + ', '.join(f"{k} {np.median([r['touch'][k] for r in R]):.2f}" for k in PARTS))
out.append('    5th percentile signed distance (mm, negative = inside OUR object), median over holds:')
for c in cls:
    R = [r for r in rows.values() if r['cons'] == c]
    if R:
        out.append(f"  {c:12s}: " + ', '.join(f"{k} {np.median([r['depth'][k] for r in R]):.1f}" for k in R[0]['depth']))
out.append('(b) median share of frames by opposition found, by consensus class:')
for c in cls:
    R = [r for r in rows.values() if r['cons'] == c]
    if R:
        out.append(f"  {c:12s}: " + ', '.join(f"{o} {np.median([r['opp'].get(o, 0) / r['n'] for r in R]):.2f}" for o in ('palm', 'side', 'pad', 'none')))
use = [h for h, r in rows.items() if r['cons'] in cls]


def v1(r):  # per frame: palm -> power, side -> intermediate, pad -> precision, none -> other; majority (same ties)
    c = Counter({'power': r['opp'].get('palm', 0), 'precision': r['opp'].get('pad', 0),
                 'intermediate': r['opp'].get('side', 0), 'other': r['opp'].get('none', 0)})
    return max(('power', 'precision', 'intermediate', 'other'), key=lambda k: (c[k], -('power', 'precision', 'intermediate', 'other').index(k)))


def pw(x):
    return 'power' if x == 'power' else 'not'


for name, f in (('V1 pad always precision', v1),
                ('V2 palm presence >= 0.5', lambda r: 'power' if r['touch']['palm'] >= 0.5 else 'precision')):
    a = [f(rows[h]) for h in use]; b = [rows[h]['cons'] for h in use]
    out.append(f"(c) {name}: kappa4 {kappa(a, b)}, kappa power {kappa([pw(x) for x in a], [pw(x) for x in b])}, "
               f"predicted {dict(Counter(a))}")
pre = [h for h in use if rows[h]['cons'] != 'other']
out.append(f"    AUROC palm presence, power vs rest (prehensile consensus, n {len(pre)}): "
           f"{auroc([rows[h]['cons'] == 'power' for h in pre], [rows[h]['touch']['palm'] for h in pre])}")
open(OUT, 'w').write('\n'.join(out) + '\n'); print('\n'.join(out))
