"""DIAGNOSTIC (after inference, reads mocap): path metric per object, tracks at the start of this work (G1 25 Oct; ep 24 the
W1 dev track as tracked) vs now (step-3 v2 4 Dec; ep 24 v2 + identity fix; ep 23 N1f + identity fix)."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, '/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts')
from score_handguard import score
G = Path(sys.argv[1]); GT = G / 't3/track_3/public'; SC = G / 't3mesh/track_3/public/mesh'
I = json.load(open(G / 'hc/inputs.json'))
S3 = G / 'mt2dl/runs/20261204-meshtrack2-3c18f06/results/meshtrack/v2'
before = {int(e): v['g1'] for e, v in I.items() if 'g1' in v}; before[24] = str(G / 'idfix/dev_ep24/poses_as_tracked.npz')
after = {e: str(S3 / f'ep{e}/poses.npz') for e in before}
after[24] = str(G / 'idfix/v2_ep24/poses.npz'); after[23] = str(G / 'n1f/dl/runs/20261205-n1f-54eb9c4/results/n1f/ep23/poses.npz')
rows = []
for ep in sorted(before):
    b, a = score(Path(before[ep]), ep, GT, SC), score(Path(after[ep]), ep, GT, SC)
    for n in a:
        rows.append({'ep': ep, 'object': n, 'before_mm': b[n]['adds_median_mm'], 'before_over20': b[n]['centre_frac_over_20mm'], 'before_tracked': b[n]['tracked'],
                     'after_mm': a[n]['adds_median_mm'], 'after_over20': a[n]['centre_frac_over_20mm'], 'after_tracked': a[n]['tracked']})
for ep in (12, 18, 27):
    a = score(S3 / f'ep{ep}/poses.npz', ep, GT, SC)
    for n in a:
        rows.append({'ep': ep, 'object': n, 'before_mm': None, 'before_tracked': None, 'after_mm': a[n]['adds_median_mm'], 'after_over20': a[n]['centre_frac_over_20mm'], 'after_tracked': a[n]['tracked']})
json.dump(rows, open(sys.argv[2], 'w'), indent=1)
for r in rows: print(r)
P = [r for r in rows if r['before_mm'] is not None]
print('paired objects', len(P), 'tracked before', sum(r['before_tracked'] for r in P), 'after', sum(r['after_tracked'] for r in P))
print('median ADD-S before %.1f after %.1f; mean before %.1f after %.1f' % (np.median([r['before_mm'] for r in P]), np.median([r['after_mm'] for r in P]), np.mean([r['before_mm'] for r in P]), np.mean([r['after_mm'] for r in P])))
print('all 20 eps now: objects', len(rows), 'tracked', sum(r['after_tracked'] for r in rows), 'median %.1f mean %.1f max %.1f' % (np.median([r['after_mm'] for r in rows]), np.mean([r['after_mm'] for r in rows]), max(r['after_mm'] for r in rows)))
