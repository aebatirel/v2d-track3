"""F1 post-hoc (descriptive, GT-free): for each arm's exact copy, over the hold, how the simulated object moves relative
to the planned grasp. Planned: the object follows OUR reference, the jaw centre c fixed in it.
Reports per hold: the jaw-centre point's distance (sim vs plan), the object's rotation error, and the part of it about
the closing axis (pivoting in the jaws). Usage: f1_pivot.py OUT_DIR REF.parquet GL.json"""
import json, sys
import numpy as np, pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot
out, ref, gl = sys.argv[1:4]
t = pq.read_table(ref); names = t.column('object_body_names')[0].as_py()
T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
sel = json.load(open(f'{out}/selection.json')); S = json.load(open(f'{out}/scores.json'))
for arm in ('G0', 'G1', 'G2'):
    try: z = np.load(f'{out}/trace_{arm}.npz')
    except FileNotFoundError: continue
    for h, s in sel.items():
        o = s['object']; j = names.index(o); c = np.array(s['arms'][arm]['c']); a = np.array(s['arms'][arm]['a'])
        hold = [x for x in S['holds'] if x['object'] == o][0]['hold']; g = s['g']; f = np.arange(g, hold[1] + 1)
        Rs = Rot.from_quat(z['SQ'][f, j][:, [1, 2, 3, 0]]); Rr = Rot.from_quat(OQ[f, j][:, [1, 2, 3, 0]])
        cs = z['SP'][f, j] + Rs.apply(c); cr = OP[f, j] + Rr.apply(c)
        dR = Rr.inv() * Rs                                     # object-frame rotation error
        rv = dR.as_rotvec(); ang = np.degrees(np.linalg.norm(rv, axis=1)); about_a = np.degrees(np.abs(rv @ a))
        q = np.linspace(0, len(f) - 1, 7).astype(int)
        print(f'{out.split("/")[-1]} {arm} {o}: frames {f[q].tolist()} | jaw-centre offset mm {np.round(1000 * np.linalg.norm(cs - cr, axis=1)[q], 0).tolist()}'
              f' | rotation error deg {np.round(ang[q], 0).tolist()} | of it about the closing axis {np.round(about_a[q], 0).tolist()}'
              f' | jaw mm {np.round(2000 * z["JQ"][f[q], int(h)].mean(1), 1).tolist()}')
