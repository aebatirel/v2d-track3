"""F8c feasibility (GT-free): copy a reference with one object shifted horizontally by D mm toward the nearest edge of the
support disc (from its frame-0 COM), every frame. Prints the frame-0 overhang before / after."""
import sys, json, numpy as np, pyarrow as pa, pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot
scene, ref, obj, D, out = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) / 1000, sys.argv[5]
z = np.load(scene, allow_pickle=True); t = pq.read_table(ref); names = t.column('object_body_names')[0].as_py(); j = names.index(obj)
T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)
c0 = z['support__shape0_pos'][:2]; r = float(z['support__shape0_scale'][0])
V = np.concatenate([z[f'{obj}__shape{s}_verts_body'] for s in range(int(z[f'{obj}__nshapes'])) if str(z[f'{obj}__shape{s}_type']) == 'MESH'])
R0 = Rot.from_quat(OQ[0, j][[1, 2, 3, 0]]); com = R0.apply(z[f'{obj}__com']) + OP[0, j]
u = com[:2] - c0; u /= np.linalg.norm(u)
over = lambda P: 1000 * (np.max((R0.apply(V) + P)[:, :2] @ u - c0 @ u) - r)
s = np.r_[u * D, 0.0]; print(f'{obj}: COM {1000*np.linalg.norm(com[:2]-c0):.0f} mm from the disc centre (r {1000*r:.0f}); overhang along u {over(OP[0, j]):.1f} -> {over(OP[0, j] + s):.1f} mm; COM inside after: {np.linalg.norm(com[:2] + s[:2] - c0) < r}')
OP[:, j] += s
cols = {c: t.column(c) for c in t.column_names}
cols['object_body_position'] = pa.array([OP.tolist()], type=t.schema.field('object_body_position').type)
pq.write_table(pa.table(cols, schema=t.schema), out)
