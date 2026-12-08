"""GL post-hoc (labelled; written after the H-G2c verdict, which it does not change). Where does the pressure map lose
grasp type? Against the model-consensus coarse label (power vs intermediate + precision, tracked holds):
  (a) palm CONTACT presence (fraction of lifted, feasible frames where the fitted hand's palm touches the object, any
      load) instead of palm LOAD share: if (a) separates the classes but the share does not, the minimum-force LP is
      what drops the palm; if neither does, the fitted hand itself misses the palm;
  (b) the same AUROCs on holds both passes saw clearly (view == clear);
  (c) the confusion of Hands23's class against the consensus.
Inference-side only (pressure-map records on our meshes; labels from images). No ground truth.
The pressure-map files are the ones G2 read: data B = E2E's pm_ep{N}.json, dev = pm/dev{N}.json.
Usage: gl_posthoc.py GL_SCORE.json IDMAP.json E2E_DIR DEV_DIR OUT.txt"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

S, IDM, B, DEV, OUT = json.load(open(sys.argv[1]))['holds'], json.load(open(sys.argv[2])), Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5]
CL = ('power', 'intermediate', 'precision')
cache = {}


def pm(ep, src):
    f = B / f'pm_ep{ep}.json' if src == 'B' else DEV / f'dev{ep}.json'
    if f not in cache:
        fr = {}
        for r in json.load(open(f))['per_frame']:
            fr.setdefault(r['object'], {})[int(r['k'])] = r
        cache[f] = fr
    return cache[f]


def auroc(lab, sc):
    lab, sc = np.asarray(lab, bool), np.asarray(sc, float); P, N = sc[lab], sc[~lab]
    return None if len(P) == 0 or len(N) == 0 else round(float(np.mean([(p > n) + 0.5 * (p == n) for p in P for n in N])), 3)


rows = []
for hid, h in sorted(S.items()):
    fr = pm(h['ep'], IDM[hid]['src'])
    R = [fr.get(h['object'], {}).get(k) for k in range(h['frames'][0], h['frames'][1] + 1)]
    R = [r for r in R if r is not None and r.get('lifted') and 'A' in r and r['A']['feasible']]
    pres = [f"{h['hand']}_palm" in r['A']['share'] for r in R if any(k.startswith(h['hand'] + '_') for k in r['A']['share'])]
    clear = all((h[p] or {}).get('view') == 'clear' for p in ('pass1', 'pass2'))
    rows.append(dict(hid=hid, cons=h['consensus'], tracked=h['tracked'], palm=h['palm'], h23=h['h23'], clear=clear,
                     presence=float(np.mean(pres)) if pres else None))
use = [r for r in rows if r['tracked'] and r['palm'] is not None and r['cons'] in CL]
out = [f"holds used (tracked, palm share, consensus coarse label): {len(use)}; power {sum(r['cons'] == 'power' for r in use)}"]
out.append(f"(a) AUROC palm LOAD share (= H-G2c): {auroc([r['cons'] == 'power' for r in use], [r['palm'] for r in use])}")
up = [r for r in use if r['presence'] is not None]
out.append(f"(a) AUROC palm CONTACT presence: {auroc([r['cons'] == 'power' for r in up], [r['presence'] for r in up])} "
           f"(n {len(up)}); median presence power {np.median([r['presence'] for r in up if r['cons'] == 'power']):.3f}, "
           f"other {np.median([r['presence'] for r in up if r['cons'] != 'power']):.3f}")
uc = [r for r in use if r['clear']]
out.append(f"(b) clear-view holds: n {len(uc)}, power {sum(r['cons'] == 'power' for r in uc)}; AUROC share "
           f"{auroc([r['cons'] == 'power' for r in uc], [r['palm'] for r in uc])}, presence "
           f"{auroc([r['cons'] == 'power' for r in uc if r['presence'] is not None], [r['presence'] for r in uc if r['presence'] is not None])}")
out.append(f"(c) Hands23 vs consensus (holds with both): {dict(Counter((r['h23'], r['cons']) for r in rows if r['h23'] and r['cons'] in CL))}")
out.append(f"    palm share > 0 on {sum(r['palm'] > 0 for r in use)} of {len(use)} holds; median share power "
           f"{np.median([r['palm'] for r in use if r['cons'] == 'power']):.3f}, other {np.median([r['palm'] for r in use if r['cons'] != 'power']):.3f}")
open(OUT, 'w').write('\n'.join(out) + '\n'); print('\n'.join(out))
