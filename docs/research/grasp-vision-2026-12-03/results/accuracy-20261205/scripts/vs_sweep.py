"""DIAGNOSTIC (reads mocap after inference): the 25 Oct precision-sweep base tracks (best pre-session pipeline, mean
registered AUC 0.868) vs now, on all 20 public episodes: path metric and the kit's registered AUC."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, '/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts'); sys.argv_ = sys.argv
from score_handguard import score
G = Path(sys.argv[1]); GT = G / 't3/track_3/public'; SC = G / 't3mesh/track_3/public/mesh'
sys.argv = [sys.argv[0], str(G), '/dev/null']
import importlib.util
spec = importlib.util.spec_from_file_location('ka', str(G / 'n1f/acc/kit_auc.py'))
SW = G / 'sweep25/runs/20261025-sweep-a894083/results/sweep/base'
S3 = G / 'mt2dl/runs/20261204-meshtrack2-3c18f06/results/meshtrack/v2'
EPS = [0, 2, 11, 12, 13, 18, 21, 22, 23, 24, 26, 27, 31, 39, 40, 41, 42, 43, 44, 45]
after = {e: S3 / f'ep{e}/poses.npz' for e in EPS}
after[24] = G / 'idfix/v2_ep24/poses.npz'; after[23] = G / 'n1f/dl/runs/20261205-n1f-54eb9c4/results/n1f/ep23/poses.npz'
kit = json.load(open(G / 'n1f/acc/kit_auc.json'))
rows, auc = [], {}
for ep in EPS:
    b, a = score(SW / f'ep{ep}/poses.npz', ep, GT, SC), score(after[ep], ep, GT, SC)
    rb = json.load(open(SW / f'ep{ep}/result.json'))['vo']
    auc[ep] = {'sweep_auc': rb['AUC'], 'sweep_obj': {k: round(v, 3) for k, v in rb['per_obj_AUC'].items()}, 'now_auc': kit[str(ep)]['after']}
    for n in a:
        rows.append({'ep': ep, 'object': n, 'sweep_mm': b[n]['adds_median_mm'], 'sweep_over20': b[n]['centre_frac_over_20mm'], 'sweep_tracked': b[n]['tracked'],
                     'now_mm': a[n]['adds_median_mm'], 'now_over20': a[n]['centre_frac_over_20mm'], 'now_tracked': a[n]['tracked']})
        print(rows[-1])
    print(ep, auc[ep])
print('objects', len(rows), 'tracked sweep', sum(r['sweep_tracked'] for r in rows), 'now', sum(r['now_tracked'] for r in rows))
print('ADD-S median of medians sweep %.2f now %.2f; mean sweep %.2f now %.2f' % (np.median([r['sweep_mm'] for r in rows]), np.median([r['now_mm'] for r in rows]), np.mean([r['sweep_mm'] for r in rows]), np.mean([r['now_mm'] for r in rows])))
print('kit AUC mean sweep %.4f now %.4f' % (np.mean([auc[e]['sweep_auc'] for e in EPS]), np.mean([auc[e]['now_auc'] for e in EPS])))
json.dump({'objects': rows, 'auc': auc}, open(sys.argv_[2], 'w'), indent=1)
