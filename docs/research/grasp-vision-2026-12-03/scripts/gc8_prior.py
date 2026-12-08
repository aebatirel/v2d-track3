"""GC8 (stepGC8_prereg.md): grasp-type finger priors from HOGraspNet hands, and the per-hold prior map for
pressure_map.py --type_prior. Scratch output (derived from HOGraspNet, academic-use terms; never in git).
  frames   HOGraspNet TRAIN subjects (subject % 5 != 0; subjects % 5 == 0 are held out for H-GC9), every extracted frame
           with >= 3 hand vertices within 10 mm of the object (as GC5), from the gc9_features.py cache;
  angles   the cache's first 15 pose features = hand_fit.bend_angles_np (fingertips at hand_fit.TIP_VERT vertices, as
           our fit's joints);
  cells    Feix class -> feix_taxonomy.csv merged17_id; per cell: mean and std of each angle over frames (std floored at
           SIG_FLOOR rad); a cell with < MIN_FRAMES frames falls back to its coarse class pool;
  holds    the hold's IMAGE type: Gemini pass 1 Feix -> merged17 cell (GL labels are never read); no Feix -> no prior.
Usage: gc8_prior.py FEAT_CACHE.npz FEIX_CSV GEM1.json IDMAP.json OUT.json"""
import csv
import json
import sys
from collections import Counter

import numpy as np

FEAT, CSV, GM1, IDM, OUT = sys.argv[1:6]
SIG_FLOOR, MIN_FRAMES = 0.10, 200
tax = {int(r['feix_id']): r for r in csv.DictReader(open(CSV))}
cell = {f: int(r['merged17_id']) for f, r in tax.items()}
z = np.load(FEAT)
tr = z['sel'] & (z['subject'] % 5 != 0)
ang, cls = z['pose'][tr, :15].astype(float), z['cls'][tr]
cc = np.array([cell[int(c)] for c in cls]); co = np.array([tax[int(c)]['power_class'].lower() for c in cls])


def stats(X):
    return dict(n=int(len(X)), mu=X.mean(0).round(4).tolist(), sig=np.maximum(X.std(0), SIG_FLOOR).round(4).tolist())


cells = {}
for c in sorted(set(cell.values())):
    k = cc == c
    if k.sum() >= MIN_FRAMES:
        cells[str(c)] = dict(stats(ang[k]), source='cell')
    else:
        cl = next(tax[f]['power_class'].lower() for f in tax if cell[f] == c)
        cells[str(c)] = dict(stats(ang[co == cl]), source=f'coarse:{cl} (cell n={int(k.sum())})')
gem = json.load(open(GM1))['labels']; idm = json.load(open(IDM)); holds = {}
for hid, h in idm.items():
    fx = (gem.get(hid) or {}).get('feix')
    if fx not in (None, ''):
        holds[f"{h['ep']}:{h['hand']}:{h['object']}:{h['frames'][0]}"] = cell[int(fx)]
subj = z['subject'][tr]
json.dump(dict(cells=cells, holds=holds, train_subjects=sorted(int(s) for s in np.unique(subj)), frames=int(tr.sum()),
               coarse={k: stats(ang[co == k]) for k in np.unique(co)}), open(OUT, 'w'), indent=1)
print('train subjects', len(np.unique(subj)), 'frames', int(tr.sum()), 'holds with prior', len(holds), Counter(holds.values()))
print({c: (v['n'], v['source']) for c, v in cells.items()})
