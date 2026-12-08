"""GC7 scoring (stepGC7_prereg.md, frozen before the run). Does the hand fit START from closed (wrap-like) fingers?
Inputs: the starting hands (pressure_map.py --start_dump: T = placement B + translation fit, before the articulated
fit), the fitted hands A (GC2 arm B dumps), GL's consensus labels and Gemini pass 1 (scoring only), and HOGraspNet's
annotated hands of GC5's 5 subjects (hog_extract.py npz) as the reference for true finger curl by grasp class.
  contact   a part touches in a frame with >= 3 of its vertices within 10 mm (as GC / GC2); hold value = share of frames
  curl      per frame, mean over index and middle of (angle at the MCP between wrist->MCP and MCP->PIP + angle at the
            PIP between MCP->PIP and PIP->DIP), degrees, from the 21 joints (MANO regressor joints; no fingertips, so
            the two sources' fingertip vertices do not matter); hold / trial value = median over frames
  H-GC7a    start hands, GL-consensus precision holds: median over holds of mean(index_prox, middle_prox) contact share.
            >= 0.80 -> 'wraps at the start' (claim supported); < 0.50 -> falsified (the fit's later terms make the
            contact); between -> partial
  H-GC7b    start hands, GL-consensus precision holds: median curl. Claim (closed like a power grasp) supported if it is
            at or above the midpoint between HOGraspNet's precision and power medians (trial medians, label classes);
            falsified if below
  Descriptive: the same for power holds, for fitted hands A, by Gemini type; HOGraspNet curl by Feix class.
Usage: gc7_score.py MANO_AUX IDMAP GL_SCORE GEM1 START_B START_D FIT_B FIT_D HOG_NPZ_DIR FEIX_CSV OUT"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from gc_classify import FING, vertex_parts  # noqa: E402

AUX, IDM, GLS, GM1, SB, SD, FB, FD, HOG, CSV, OUT = sys.argv[1:12]
P = vertex_parts(np.load(AUX)); idm = json.load(open(IDM)); gl = json.load(open(GLS))['holds']
L1 = json.load(open(GM1))['labels']; tax = {int(r['feix_id']): r for r in csv.DictReader(open(CSV))}
CL = ('power', 'intermediate', 'precision'); CM = 0.010; GC5_SUBJ = {43, 63, 83, 84, 93}
PARTS = ('palm', 'thumb') + FING + tuple(f + '_prox' for f in FING)


def ang(a, b):
    return np.degrees(np.arccos(np.clip((a * b).sum(-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1) + 1e-12), -1, 1)))


def curl(J):
    J = np.asarray(J, float); out = []
    for m, p, d in ((5, 6, 7), (9, 10, 11)):
        b0, b1, b2 = J[:, m] - J[:, 0], J[:, p] - J[:, m], J[:, d] - J[:, p]
        out.append(ang(b0, b1) + ang(b1, b2))
    return np.mean(out, 0)


def coarse(l):
    if not l or l.get('view') == 'not_visible' or l.get('contact') != 'prehensile':
        return 'other'
    return l.get('power_class') if l.get('power_class') in CL else 'other'


def med(x):
    x = [v for v in x if v is not None]
    return round(float(np.median(x)), 3) if x else None


def hold_stats(db, dd):
    S = {}
    for hid, h in idm.items():
        z = np.load(Path(db if h['src'] == 'B' else dd) / f"hand_ep{h['ep']}_{h['object']}_{h['hand']}_{h['frames'][0]}.npz")
        t = {k: float(np.mean([(np.abs(s[P[k]]) <= CM).sum() >= 3 for s in z['sd']])) for k in PARTS}
        S[hid] = dict(touch=t, curl=float(np.median(curl(z['J']))), prox=(t['index_prox'] + t['middle_prox']) / 2,
                      n=len(z['sd']))
    return S


cons = {h: gl[h]['consensus'] for h in gl if gl[h]['consensus'] in CL + ('other',)}
gem = {h: coarse(L1.get(h)) for h in gl}
ST, FT = hold_stats(SB, SD), hold_stats(FB, FD)
# HOGraspNet reference (GC5's subjects): per trial median curl, by label class and Feix class
hog = defaultdict(list); hogf = defaultdict(list)
for f in sorted(Path(HOG).glob('*.npz')):
    z = np.load(f)
    if int(z['subject']) not in GC5_SUBJ:
        continue
    c = curl(z['J'])
    for tr in np.unique(z['trial']):
        v = float(np.median(c[z['trial'] == tr])); fx = int(z['seq_class'])
        hog[tax[fx]['power_class'].lower()].append(v); hogf[fx].append(v)
ref = {c: dict(n=len(v), median=med(v), q25=round(float(np.percentile(v, 25)), 1), q75=round(float(np.percentile(v, 75)), 1))
       for c, v in hog.items()}
mid = (ref['precision']['median'] + ref['power']['median']) / 2
prec = [h for h in cons if cons[h] == 'precision']; powr = [h for h in cons if cons[h] == 'power']
V = {}
s7a = med([ST[h]['prox'] for h in prec])
V['H-GC7a'] = dict(stat=s7a, n=len(prec), fitted_A=med([FT[h]['prox'] for h in prec]),
                   verdict=('claim supported (wraps at the start)' if s7a >= 0.80 else 'falsified' if s7a < 0.50 else 'partial'))
s7b = med([ST[h]['curl'] for h in prec])
V['H-GC7b'] = dict(stat_deg=s7b, n=len(prec), hog_precision=ref['precision']['median'], hog_power=ref['power']['median'],
                   midpoint=round(mid, 3), verdict='claim supported (closed)' if s7b >= mid else 'falsified')
D = dict(
    hog_curl=ref, hog_curl_by_feix={f"{k} {tax[k]['name']}": med(v) for k, v in sorted(hogf.items())},
    start=dict(prox_power=med([ST[h]['prox'] for h in powr]), curl_power=med([ST[h]['curl'] for h in powr]),
               curl_precision=s7b, touch_by_class={c: {p: med([ST[h]['touch'][p] for h in cons if cons[h] == c]) for p in PARTS}
                                                  for c in ('power', 'precision')}),
    fitted_A=dict(prox_precision=V['H-GC7a']['fitted_A'], prox_power=med([FT[h]['prox'] for h in powr]),
                  curl_precision=med([FT[h]['curl'] for h in prec]), curl_power=med([FT[h]['curl'] for h in powr])),
    by_gemini={c: dict(n=sum(gem[h] == c for h in idm), start_curl=med([ST[h]['curl'] for h in idm if gem[h] == c]),
                       start_prox=med([ST[h]['prox'] for h in idm if gem[h] == c]),
                       fitted_prox=med([FT[h]['prox'] for h in idm if gem[h] == c])) for c in ('power', 'precision', 'intermediate')},
    curl_change_fit_minus_start=med([FT[h]['curl'] - ST[h]['curl'] for h in idm]),
    frames_match=all(ST[h]['n'] == FT[h]['n'] for h in idm),
    per_hold={h: dict(cons=cons.get(h), gemini=gem.get(h), start_curl=round(ST[h]['curl'], 1), fit_curl=round(FT[h]['curl'], 1),
                      start_prox=round(ST[h]['prox'], 3), fit_prox=round(FT[h]['prox'], 3)) for h in sorted(idm)})
json.dump(dict(verdicts=V, descriptive=D), open(OUT, 'w'), indent=1)
print(json.dumps(dict(verdicts=V, descriptive={k: v for k, v in D.items() if k not in ('per_hold', 'hog_curl_by_feix')}), indent=1))
