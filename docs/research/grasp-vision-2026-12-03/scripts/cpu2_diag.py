"""CPU2 descriptive diagnostic (GT-free): per arm and object, from the arm's exact-copy zero-action replay (zero.npz,
tools/cpu_glock_zero.sh) against OUR reference: the kit-style ADD AUC (1-9 cm), the object's highest rise above its
frame-0 height in the simulation vs in the reference during its grasp-lock hold, and the median ADD (cm) during the hold.
Usage: cpu2_diag.py ARM_DIR [ARM_DIR ...]   (each ARM_DIR from tools/cpu_glock_zero.sh)"""
import glob, json, sys
import numpy as np
import pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as R

THR = np.arange(0.01, 0.10, 0.01); AX = np.linspace(0, 1, THR.size)
rng = np.random.default_rng(0); PTS = rng.normal(size=(500, 3)); PTS = 0.05 * PTS / np.linalg.norm(PTS, axis=1, keepdims=True)
for arm in sys.argv[1:]:
    ref = glob.glob(f'{arm}/processed/*/*/ref_gl_ilc.parquet')[0]; gl = json.load(open(glob.glob(f'{arm}/processed/*/*/ref_gl_grasp_lock.json')[0]))
    t = pq.read_table(ref); names = t.column('object_body_names')[0].as_py()
    T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    OQ = np.array(t.column('object_body_wxyz')[0].as_py(), float).reshape(T, len(names), 4)[..., [1, 2, 3, 0]]
    z = np.load(f'{arm}/zero.npz'); L = [str(x) for x in z['labels']]; fr = np.asarray(z['frame']).astype(int); ok = (fr >= 0) & (fr < T)
    out = {}
    for j, n in enumerate(names):
        i = L.index(f'track3_{n}/object'); f = fr[ok]; sp = z['q'][ok, i, :3]; sq = z['q'][ok, i, 3:7]
        off = np.einsum('fij,vj->fvi', R.from_quat(sq).as_matrix() - R.from_quat(OQ[f, j]).as_matrix(), PTS) + (sp - OP[f, j])[:, None]
        add = np.linalg.norm(off, axis=-1).mean(-1); auc = float(np.trapezoid([np.mean(add < x) for x in THR], x=AX))
        ph = [x for x in gl['phases'] if x['object'] == n]
        r = dict(auc=round(auc, 3))
        if ph:
            h0, h1 = int(ph[0]['hold_from']), int(ph[0]['end']); m = (f >= h0) & (f <= h1)
            r.update(hold=[h0, h1], hand=ph[0]['hand'], sim_rise_max_cm=round(100 * float((sp[m, 2] - sp[0, 2]).max()), 1),
                     ref_rise_max_cm=round(100 * float((OP[f[m], j, 2] - OP[0, j, 2]).max()), 1),
                     hold_add_median_cm=round(100 * float(np.median(add[m])), 1))
        out[n] = r
    print(arm.rstrip('/').split('/')[-1], json.dumps(out))
