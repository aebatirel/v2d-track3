"""Post-hoc: open-loop rollouts, the held object's displacement in the planned gripper frame (x: hand x, y: closing
axis, z: approach) and rotation, per frame through the grasp and lift. Usage: slipframe.py OUT_DIR REF.parquet HOLD_IDX"""
import json, sys
import numpy as np, pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot
out, ref, hi = sys.argv[1], sys.argv[2], sys.argv[3]
t = pq.read_table(ref); names = t.column('object_body_names')[0].as_py()
T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
sel = json.load(open(f'{out}/selection.json')); s = list(sel.values())[int(hi)]; o = s['object']; j = names.index(o); g = s['g']
z = np.load(f'{out}/trace_G1.npz'); A = s['arms']['G1']; R = np.array(A['R']); c = np.array(A['c'])
for f in range(g - 2, g + 50, 3):
    Rr = Rot.from_quat(OQ[f, j][[1, 2, 3, 0]]).as_matrix(); Rs = Rot.from_quat(z['SQ'][f, j][[1, 2, 3, 0]]).as_matrix()
    Hp = Rr @ R                                                   # planned gripper frame (object follows the reference)
    cs = z['SP'][f, j] + Rs @ c; cp = OP[f, j] + Rr @ c          # jaw-centre point on the object: sim vs plan
    d = Hp.T @ (cs - cp) * 1000; rv = Rot.from_matrix(Hp.T @ Rs @ Rr.T @ Hp).as_rotvec()
    print(f'f{f} jaw {2000 * z["JQ"][f, int(list(sel.keys())[int(hi)])].mean():5.1f} mm  disp xyz mm {np.round(d, 1)}  rot xyz deg {np.round(np.degrees(rv), 1)}  NC {z["NC"][f, int(hi)].astype(int).tolist()}  ref dz cm {100 * (OP[f, j, 2] - OP[g, j, 2]):.1f}')
