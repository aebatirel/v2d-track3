"""F6 label sanity check (stepF6_prereg.md), run before any G5 rollout. The generic thin-part label of franka_grasp.py
(thin_part) is compared with f4_where.py's pot label (handle when the 1 cm slice along the pot's body z is < 5 cm wide)
on every pot arm selection of F4 / F5. GT-free: the sim scene's own hulls, our selections.
Scalars only; the grasp poses stay in the scratchpad.
Usage (python with mujoco): f6_label_check.py RUN_DIR:SCENE.npz ..."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../../../pipeline'))
from franka_grasp import load_scene, thin_part

bad, n = [], 0
for spec in sys.argv[1:]:
    run, scene = spec.split(':')
    S = load_scene(scene); ob = S['objects']['white_pot']; f = thin_part(ob)
    V = np.concatenate(ob['hulls']); m = V.min(0); zz = V[:, 2] - m[2]; edge = None
    for lo in np.arange(0, zz.max(), 0.01):
        s = V[(zz >= lo) & (zz < lo + 0.01)]
        if len(s) and np.ptp(s[:, 1]) < 0.05 and lo > 0.1: edge = lo; break
    sel = json.load(open(f'{run}/selection.json')); sel = sel[list(sel)[0]]
    if sel['object'] != 'white_pot': continue
    print(run.split('/')[-1], 'slice widths (cm)', f.widths_cm)
    for arm, v in sel['arms'].items():
        if arm == 'G0': continue
        old = 'handle' if (edge is not None and v['c'][2] - m[2] > edge) else 'body'
        new = 'thin' if f(v['c']) else 'body'; n += 1
        ok = (old == 'handle') == (new == 'thin')
        if not ok: bad.append((run.split('/')[-1], arm, old, new))
        print('  ', arm, 'f4_where', old, 'generic', new, 'agree' if ok else 'DISAGREE')
print(json.dumps(dict(compared=n, disagree=bad, verdict='pass' if not bad else 'fail')))
