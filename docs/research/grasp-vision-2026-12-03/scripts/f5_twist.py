"""F5 post-hoc: how a grip loses the object (GT-free: OUR reference path, the sim trace of the exact copy, our selection).
Per run and arm, at frames g-28 (approach start), g-8 (squeeze start), g, g+5, g+10, g+20, mid-hold and hold end:
  twist_deg: the sim object's rotation away from our reference, about the jaw axis (the gripper's closing axis, carried
             by the reference pose; the hand follows the reference);
  other_deg: the rest of that rotation (about axes perpendicular to the jaw axis);
  grip_cm:   how far the grip point on the object has moved away from where the reference carries it;
  contacts:  jaw-object contacts; jaw_mm: jaw opening.
Scalars only; grasp poses stay in the scratchpad.
Usage: f5_twist.py RUN_DIR:ARM:HIVE_DIR ... > out.txt"""
import json, sys
import numpy as np, pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot

for spec in sys.argv[1:]:
    d, arm, hive = spec.split(':')
    S = json.load(open(f'{d}/scores.json')); sel = json.load(open(f'{d}/selection.json')); sel = sel[list(sel)[0]]
    h = S['holds'][0]; o = h['object']; g = h['g']; h0, e = h['hold']
    tb = pq.read_table(hive + '/ref_gl_ilc.parquet'); names = tb.column('object_body_names')[0].as_py(); j = names.index(o)
    OP = np.array(tb.column('object_body_position')[0].as_py(), float).reshape(-1, len(names), 3)
    OQ = np.array(tb.column('object_body_wxyz')[0].as_py(), float).reshape(-1, len(names), 4)
    t = np.load(f'{d}/trace_{arm}.npz'); T = len(t['SP'])
    c = np.array(sel['arms'][arm]['c']); ax = np.array(sel['arms'][arm]['a']); ax /= np.linalg.norm(ax)
    row = []
    for f in [max(g - 28, 0), max(g - 8, 0), g, g + 5, g + 10, g + 20, (h0 + e) // 2, e]:
        f = min(f, T - 1)
        Rr = Rot.from_quat(OQ[f, j][[1, 2, 3, 0]]); Rs = Rot.from_quat(t['SQ'][f, j][[1, 2, 3, 0]])
        rv = (Rs * Rr.inv()).as_rotvec(); jw = Rr.apply(ax)
        tw = float(np.degrees(rv @ jw)); ot = float(np.degrees(np.linalg.norm(rv - (rv @ jw) * jw)))
        gp = float(100 * np.linalg.norm((t['SP'][f, j] + Rs.apply(c)) - (OP[f, j] + Rr.apply(c))))
        row.append(dict(f=f - g, twist_deg=round(tw, 1), other_deg=round(ot, 1), grip_cm=round(gp, 1),
                        contacts=int(t['NC'][f, 0].sum()), jaw_mm=round(2000 * float(t['JQ'][f, 0].mean()), 1)))
    r = S['arms'][arm][o]
    print(f"{d.split('/')[-1]} {arm} {o} on_path {r['on_path']}/8 lift {r['lift']}/8 F_min {h['arms'][arm]['Fmin_N']} F {h['arms'][arm]['F_N']} w {h['arms'][arm]['width_mm']}")
    for x in row: print('   ', json.dumps(x))
