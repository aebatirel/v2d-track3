"""Post-hoc descriptive (CPU3, GT-free): during the carrying hold, is the object's offset from OUR reference due to the
wrist not tracking, or to the object sitting differently in the hand? Per arm: median over hold frames of
|sim wrist - ref wrist| (cm), |sim object - ref object| (cm), and the change of the object's position in the palm body
frame (hand_C_MC) between the start of the lift and later hold frames (cm). Usage: slip.py ARM_DIR ..."""
import glob, json, sys
import numpy as np, pyarrow.parquet as pq
from scipy.spatial.transform import Rotation as R
for arm in sys.argv[1:]:
    ref = glob.glob(f'{arm}/processed/*/*/ref_gl_ilc.parquet')[0]; gl = json.load(open(glob.glob(f'{arm}/processed/*/*/ref_gl_grasp_lock.json')[0]))
    t = pq.read_table(ref); names = t.column('object_body_names')[0].as_py(); T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    z = np.load(f'{arm}/zero.npz'); L = [str(x) for x in z['labels']]; fr = np.asarray(z['frame']).astype(int)
    for ph in gl['phases']:
        n = ph['object']; j = names.index(n); hd = ph['hand']; i = L.index(f'track3_{n}/object'); p = L.index(f'{hd}_sharpa_wave/{hd}_hand_C_MC')
        WP = np.array(t.column(f'robot_{hd}_wrist_position')[0].as_py(), float).reshape(T, 3)
        sw = np.stack([z['q'][:, L.index(f'{hd}_wrist_p{a}_body'), :3] for a in 'xyz'], 0)[2]
        h0, h1 = int(ph['hold_from']), int(ph['end']); m = (fr >= h0) & (fr <= h1); f = fr[m]
        rr = OP[f, j, 2] - OP[0, j, 2]; lift = rr >= 0.02
        if not lift.any(): print(arm, n, 'no lifted frames'); continue
        ew = 100 * np.linalg.norm(sw[m] - WP[f], axis=1); eo = 100 * np.linalg.norm(z['q'][m, i, :3] - OP[f, j], axis=1)
        Rp = R.from_quat(z['q'][m, p, 3:7]); loc = Rp.inv().apply(z['q'][m, i, :3] - z['q'][m, p, :3])
        k0 = np.argmax(lift); dl = 100 * np.linalg.norm(loc - loc[k0], axis=1)
        print(arm.rstrip('/').split('/')[-1], n, f'lifted frames {int(lift.sum())}: median |wrist err| {np.median(ew[lift]):.1f} cm, median |object err| {np.median(eo[lift]):.1f} cm,',
              f'object-in-palm drift from first lifted frame: median {np.median(dl[lift]):.1f}, max {dl[lift].max():.1f} cm')
