"""Post-hoc descriptive (CPU3, GT-free): per arm, over the carrying hold, the simulated object's rise vs OUR reference's
and the distance from the carrying palm body (hand_C_MC) to the object's origin. Usage: hold_track.py ARM_DIR ..."""
import glob, json, sys
import numpy as np, pyarrow.parquet as pq
for arm in sys.argv[1:]:
    ref = glob.glob(f'{arm}/processed/*/*/ref_gl_ilc.parquet')[0]; gl = json.load(open(glob.glob(f'{arm}/processed/*/*/ref_gl_grasp_lock.json')[0]))
    t = pq.read_table(ref); names = t.column('object_body_names')[0].as_py(); T = len(np.array(t.column('robot_left_wrist_position')[0].as_py()).reshape(-1, 3))
    OP = np.array(t.column('object_body_position')[0].as_py(), float).reshape(T, len(names), 3)
    z = np.load(f'{arm}/zero.npz'); L = [str(x) for x in z['labels']]; fr = np.asarray(z['frame']).astype(int)
    for ph in gl['phases']:
        n = ph['object']; j = names.index(n); i = L.index(f'track3_{n}/object'); hd = ph['hand']; p = L.index(f'{hd}_sharpa_wave/{hd}_hand_C_MC')
        h0, h1 = int(ph['hold_from']), int(ph['end']); m = (fr >= h0) & (fr <= h1); f = fr[m]
        sr = 100 * (z['q'][m, i, 2] - z['q'][fr == fr[0], i, 2][0]); rr = 100 * (OP[f, j, 2] - OP[0, j, 2])
        d = 100 * np.linalg.norm(z['q'][m, i, :3] - z['q'][m, p, :3], axis=1)
        q = np.linspace(0, len(f) - 1, 9).astype(int)
        print(arm.rstrip('/').split('/')[-1], n, hd, 'frames', f[q].tolist(), '| sim rise cm', np.round(sr[q], 1).tolist(), '| ref rise cm', np.round(rr[q], 1).tolist(),
              '| palm-obj cm', np.round(d[q], 1).tolist(), '| frac hold frames sim rise >= half ref rise (where ref >= 2 cm):',
              round(float(np.mean(sr[rr >= 2] >= 0.5 * rr[rr >= 2])), 2) if (rr >= 2).any() else None)
