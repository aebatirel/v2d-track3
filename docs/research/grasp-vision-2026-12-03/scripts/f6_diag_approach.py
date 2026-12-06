import json, sys
import numpy as np, pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as Rot
for spec in sys.argv[1:]:
    d, arm, hive = spec.split(':')
    S = json.load(open(f'{d}/scores.json')); h = S['holds'][0]; o = h['object']; g = h['g']
    tb = pq.read_table(hive + '/ref_gl_ilc.parquet'); names = tb.column('object_body_names')[0].as_py(); j = names.index(o)
    OP = np.array(tb.column('object_body_position')[0].as_py(), float).reshape(-1, len(names), 3)
    OQ = np.array(tb.column('object_body_wxyz')[0].as_py(), float).reshape(-1, len(names), 4)
    t = np.load(f'{d}/trace_{arm}.npz')
    print(d.split('/')[-1], 'keys', list(t.keys()))
    for f in range(max(0, g - 40), g + 1, 2):
        dp = 100 * np.linalg.norm(t['SP'][f, j] - OP[f, j])
        ang = np.degrees((Rot.from_quat(t['SQ'][f, j][[1, 2, 3, 0]]) * Rot.from_quat(OQ[f, j][[1, 2, 3, 0]]).inv()).magnitude())
        refmove = 100 * np.linalg.norm(OP[f, j] - OP[max(0, g - 40), j])
        print(f'  f{f - g:+d} com_off_cm {dp:.2f} rot_deg {ang:.1f} contacts {t["NC"][f].tolist()} jaw_mm {2000 * float(t["JQ"][f, 0].mean()):.1f} ref_moved_cm {refmove:.2f}')
