"""F4 post-hoc: where on the white pot each arm grips (GT-free: the sim scene's own collision hulls, our selection).
The pot's hulls span a ~19 cm body and a long handle along the body-frame +z axis. A 1 cm slice along z belongs to the
handle when its y-extent is < 5 cm. Per pot hold and arm: body or handle, the grip centre's distance from where the handle
leaves the body (cm, along z), the grip width, the overlap with other objects (pen_other_mm) and the on-path copies.
Scalars only; the grasp poses stay in the scratchpad.
Usage: f4_where.py RUN_DIR:SCENE.npz ... > out.txt"""
import json, sys
import numpy as np

for spec in sys.argv[1:]:
    run, scene = spec.split(':')
    z = np.load(scene, allow_pickle=True); V = []; i = 0
    while f'white_pot__shape{i}_verts_body' in z: V.append(z[f'white_pot__shape{i}_verts_body']); i += 1
    V = np.concatenate(V); m = V.min(0); zz = V[:, 2] - m[2]
    edge = None
    for lo in np.arange(0, zz.max(), 0.01):
        s = V[(zz >= lo) & (zz < lo + 0.01)]
        if len(s) and np.ptp(s[:, 1]) < 0.05 and lo > 0.1: edge = lo; break
    S = json.load(open(f'{run}/scores.json')); sel = json.load(open(f'{run}/selection.json'))
    sel = sel[list(sel)[0]]['arms']; h = S['holds'][0]; o = h['object']
    row = {}
    for a, v in sel.items():
        if a == 'G0': continue
        cz = float(v['c'][2] - m[2]); part = 'handle' if (edge is not None and cz > edge) else 'body'
        r = S['arms'].get(a, {}); r = r.get(o) if 'missing' not in r else None
        row[a] = dict(part=part, along_handle_cm=round(100 * (cz - edge), 1) if part == 'handle' else None,
                      width_mm=round(1000 * v['w'], 1), F_min_N=h['arms'][a]['Fmin_N'], pen_other_mm=h['arms'][a]['pen_other_mm'],
                      on_path=r['on_path'] if r else None)
    print(run.split('/')[-1], 'objects', S['objects'], 'handle starts at z', round(100 * edge, 1) if edge is not None else None, 'cm')
    for a, r in row.items(): print('  ', a, json.dumps(r))
