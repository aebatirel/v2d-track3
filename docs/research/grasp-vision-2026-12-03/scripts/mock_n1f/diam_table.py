"""Diameter per (episode, object) in step 3 and N1e logs (parsed as n1e_posthoc_diam.py) and the FP_SEED=0 prediction."""
import sys, json, numpy as np, trimesh
sys.path.insert(0, '/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts')
from n1e_posthoc_diam import diameters
from pathlib import Path
from scipy.spatial import ConvexHull
from scipy.spatial.distance import pdist
S3 = Path(sys.argv[1]); NE = Path(sys.argv[2])
pred = {}
for n in ('white_pot', 'water_pitcher', 'plastic_dish_rack'):
    V = np.asarray(trimesh.load(f'/home/user/v2d-track3/meshes/library_v2/{n}.glb', force='mesh').vertices)
    np.random.seed(0); P = V[np.random.choice(len(V), size=10000, replace=False)]; pred[n] = float(pdist(P[ConvexHull(P).vertices]).max())
print('seed-0 predicted', {k: '%.10f' % v for k, v in pred.items()})
rows = {}
for d in sorted(S3.glob('ep*'), key=lambda p: int(p.name[2:])):
    ep = int(d.name[2:]); a = diameters(d / 'log.txt'); b = diameters(NE / d.name / 'log.txt') if (NE / d.name / 'log.txt').exists() else {}
    for o in a:
        if o in pred:
            rows[f'{ep}:{o}'] = {'step3': a[o], 'n1e': b.get(o), 'pred_seed0': pred[o], 'step3_eq_pred': abs(a[o] - pred[o]) < 1e-9,
                                 'n1e_eq_pred': None if b.get(o) is None else abs(b[o] - pred[o]) < 1e-9}
            print(ep, o, '%.10f' % a[o], '%.10f' % b[o] if b.get(o) else '-', 'step3=pred' if rows[f'{ep}:{o}']['step3_eq_pred'] else '', 'n1e=pred' if rows[f'{ep}:{o}']['n1e_eq_pred'] else '')
json.dump({'pred_seed0': pred, 'rows': rows}, open(sys.argv[3], 'w'), indent=1)
