"""Score C2 (README §6): do HACO contacts make the physics consistent more often than MediaPipe proximity contacts?
CPU only. Inputs: the C1 dump (score_c1_mano.py --dump: fitted placement-B HACO contact vertices in our perceived
object frame), our references (MediaPipe contact slots), the public scans, and mocap (scoring only).

Definitions fixed on 2026-12-04, before any WiLoR / HACO output existed:
- Frames: per object o, the frames of the C1 holds on o (8 thin-object holds, episodes 18, 24, 39) in which mocap
  shows o lifted off the table: origin height >= rest height + 2 cm (rest = median of the episode's first 10 frames;
  mocap z is up). Lifted frames have no table support, so the hands carry the whole load.
- Required wrench in o's frame: F = R^T (a - g) per unit mass (mocap positions, Savitzky-Golay window 9, order 2,
  20.25 fps; g = (0, 0, -9.81)); torque about the centre of mass 0 (inertial torque neglected, as
  hand-biomech-scripts/grasp_lp.py). Without a force cap, feasibility does not depend on the mass, so the README's
  "mass band" does not enter.
- Contacts on o at frame k, from every hand whose hold on o covers k:
  HACO: the dumped vertices, merged per 1 cm voxel (mean position); force direction = minus the outward face normal of
    the nearest scan sample (scan winding is consistent; normals mostly outward).
  MediaPipe: the reference's contact slots with part id = o + 1 (positions and its "into the object" normals), moved
    into the reference's object frame.
- Centre of mass: the scan's area-weighted centroid (HACO, scan frame); library_v3's centroid (reference frame; within
  5 mm of the scan frame for these objects).
- Friction: mu = 1.0, 8-edge pyramid inscribed in the cone (conservative). LP (HiGHS): exists f_i in the cones with
  sum f_i = F and sum (p_i - c) x f_i = 0. No contact -> infeasible.
- C2 falsified if the pooled feasibility rate with HACO contacts is not higher than with MediaPipe contacts. Also
  reported: per hold, and pooled without episode 24 (whose object tracking failed, 15-18 cm).
- P3 (with --egotac): the LP's objective is the total normal force, so its optimum F_min (per unit mass; the mass
  is constant within a hold, so ranks do not depend on it) is the physics minimum on HACO contacts. Per hold, over
  its lifted frames where the HACO LP is feasible (>= 10 frames), Spearman rho between F_min(k) and EgoTac's total
  force (all 1556 vertices, colour frame k + 1). P3 falsified if the median rho over holds <= 0.3. The same with
  MediaPipe-contact F_min is reported as a second reference.
Usage: python score_c2_lp.py --dump DIR --inputs IN.json --gt T3_PUBLIC_ROOT --meshes MESH_ROOT --out OUT.json
       [--egotac DIR_WITH_epN.npz]"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import trimesh
from scipy.optimize import linprog
from scipy.signal import savgol_filter
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO / 'docs' / 'research' / 'approaches-2026-10-25' / 'approach3-scripts'))
THIN = {'mini_dust_pan', 'mini_sweeper', 'wooden_piece_1', 'wooden_piece_2'}
G = np.array([0.0, 0.0, -9.81])
FPS = 20.25
MU = 1.0


def edges(n, mu=MU, m=8):
    n = n / np.linalg.norm(n)
    t1 = np.cross(n, [1.0, 0, 0]) if abs(n[0]) < 0.9 else np.cross(n, [0, 1.0, 0])
    t1 /= np.linalg.norm(t1)
    t2 = np.cross(n, t1)
    r = mu * np.cos(np.pi / m)   # inscribed pyramid
    return [n + r * (np.cos(a) * t1 + np.sin(a) * t2) for a in 2 * np.pi * np.arange(m) / m]


def feasible(P, N, F, c):
    """(feasible, minimum total normal force per unit mass or nan)"""
    if not len(P):
        return False, float('nan')
    cols = []
    for p, n in zip(P, N):
        for e in edges(n):
            cols.append(np.r_[e, np.cross(p - c, e)])
    A = np.array(cols).T
    b = np.r_[F, 0, 0, 0]
    r = linprog(np.ones(A.shape[1]), A_eq=A, b_eq=b, bounds=[(0, None)] * A.shape[1], method='highs')
    return r.status == 0, (float(r.fun) if r.status == 0 else float('nan'))


def voxel_merge(X, size=0.01):
    key = np.floor(X / size).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    return np.stack([X[inv == i].mean(0) for i in range(inv.max() + 1)])


def main():
    from common import load_ref, hold_list
    ap = argparse.ArgumentParser()
    ap.add_argument('--dump', required=True)
    ap.add_argument('--inputs', required=True)
    ap.add_argument('--gt', required=True)
    ap.add_argument('--meshes', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--egotac')
    a = ap.parse_args()
    spec = json.load(open(a.inputs))
    scans, lib = {}, {}
    res, pooled = [], {'haco': [], 'mp': [], 'haco_no24': [], 'mp_no24': []}
    for ep_s, sp in sorted(spec.items(), key=lambda x: int(x[0])):
        ep = int(ep_s)
        d = load_ref(sp['ref'])
        names = d['names']
        Dp = Path(a.dump) / f'c1_contacts_ep{ep}.npz'
        Z = np.load(Dp) if Dp.exists() else None
        if Z is not None:
            off = np.r_[0, np.cumsum(Z['n'])]
        rows = pq.read_table(Path(a.gt) / 'data' / 'chunk-000' / f'episode_{ep:06d}.parquet',
                             columns=['observation.objects']).column('observation.objects').to_pylist()
        holds = [h for h in hold_list(sp['ref']) if h['end'] - h['start'] >= 15 and h['object'] in THIN]
        for o in sorted({h['object'] for h in holds}):
            if o not in scans:
                p = Path(a.meshes) / o / f'{o}.glb'
                m = trimesh.load(p if p.exists() else Path(a.meshes) / o / f'{o}_visual.glb', force='mesh')
                S, fi = trimesh.sample.sample_surface(m, 200_000, seed=0)
                scans[o] = (cKDTree(np.asarray(S)), -np.asarray(m.face_normals[fi]), np.asarray(m.centroid))
                lib[o] = np.asarray(trimesh.load(REPO / 'meshes' / 'library_v3' / f'{o}.glb', force='mesh').centroid)
            kd, inward, com = scans[o]
            j = [x['name'] for x in rows[0]].index(o)
            X = np.array([r[j]['pose'][:3] for r in rows], float)
            Q = np.array([r[j]['pose'][3:7] for r in rows], float)
            R = Rot.from_quat(Q[:, [1, 2, 3, 0]])
            acc = savgol_filter(X, 9, 2, deriv=2, axis=0) * FPS ** 2
            lifted = X[:, 2] >= np.median(X[:10, 2]) + 0.02
            jr = names.index(o)
            mpc = {hand: (np.array(d['t'].column(f'mano_{hand}_object_contact_positions')[0].as_py(), float).reshape(d['T'], -1, 3),
                          np.array(d['t'].column(f'mano_{hand}_object_contact_normals')[0].as_py(), float).reshape(d['T'], -1, 3))
                   for hand in ('left', 'right')}
            covers = {}
            for hi, h in enumerate(holds):
                if h['object'] == o:
                    for k in range(h['start'], h['end']):
                        covers.setdefault(k, []).append((hi, h['hand']))
            for k in sorted(covers):
                if k >= len(rows) or not lifted[k]:
                    continue
                F = R[k].inv().apply(acc[k] - G)
                # HACO (C1 dump; hold ids there are indices into the same filtered, ordered hold list)
                P = np.zeros((0, 3))
                if Z is not None:
                    sel = np.nonzero((Z['k'] == k) & (Z['object'] == o))[0]
                    if len(sel):
                        P = voxel_merge(np.concatenate([Z['pts'][off[i]:off[i + 1]] for i in sel]))
                N = inward[kd.query(P)[1]] if len(P) else np.zeros((0, 3))
                fh, fminh = feasible(P, N, F, com)
                # MediaPipe reference slots
                Pm, Nm = [], []
                Tw = d['OR'][jr][k]
                for _, hand in covers[k]:
                    pid = d[f'pid_{hand}'][k]
                    pos, nrm = mpc[hand][0][k], mpc[hand][1][k]
                    for s in np.nonzero(pid == jr + 1)[0]:
                        Pm.append(Tw.inv().apply(pos[s] - d['OP'][k, jr]))
                        Nm.append(Tw.inv().apply(nrm[s]))
                fm, fminm = feasible(np.array(Pm), np.array(Nm), F, lib[o])
                res.append({'ep': ep, 'object': o, 'k': int(k), 'hands': [hd for _, hd in covers[k]],
                            'holds': [hi for hi, _ in covers[k]], 'n_haco': int(len(P)), 'n_mp': len(Pm),
                            'haco': bool(fh), 'mp': bool(fm), 'fmin_haco': fminh, 'fmin_mp': fminm})
                pooled['haco'].append(fh)
                pooled['mp'].append(fm)
                if ep != 24:
                    pooled['haco_no24'].append(fh)
                    pooled['mp_no24'].append(fm)
        print(ep, 'done', flush=True)
    rate = {k: (round(float(np.mean(v)), 3) if v else None) for k, v in pooled.items()}
    per = {}
    for r in res:
        key = f"ep{r['ep']} {r['object']}"
        per.setdefault(key, {'frames': 0, 'haco': 0, 'mp': 0, 'n_haco_p50': [], 'n_mp_p50': []})
        q = per[key]
        q['frames'] += 1
        q['haco'] += r['haco']
        q['mp'] += r['mp']
        q['n_haco_p50'].append(r['n_haco'])
        q['n_mp_p50'].append(r['n_mp'])
    for q in per.values():
        q['n_haco_p50'] = float(np.median(q['n_haco_p50']))
        q['n_mp_p50'] = float(np.median(q['n_mp_p50']))
    p3 = None
    if a.egotac:
        from scipy.stats import spearmanr
        p3 = {'holds': {}}
        for src in ('haco', 'mp'):
            rhos = []
            for key in sorted({(r['ep'], hi) for r in res for hi in r['holds']}):
                ep, hi = key
                e = Path(a.egotac) / f'ep{ep}.npz'
                if not e.exists():
                    continue
                fo = np.load(e)['force'].sum(1)
                fr = [r for r in res if r['ep'] == ep and hi in r['holds'] and r[src] and r['k'] + 1 < len(fo)]
                if len(fr) < 10:
                    continue
                rho = float(spearmanr([r[f'fmin_{src}'] for r in fr], [fo[r['k'] + 1] for r in fr])[0])
                p3['holds'].setdefault(f'ep{ep} hold{hi}', {})[src] = {'frames': len(fr), 'rho': round(rho, 3)}
                rhos.append(rho)
            p3[f'median_rho_{src}'] = round(float(np.median(rhos)), 3) if rhos else None
        p3['P3'] = ('no hold with >= 10 feasible frames' if p3['median_rho_haco'] is None else
                    'falsified' if p3['median_rho_haco'] <= 0.3 else 'not falsified')
    verdict = ('no lifted frames' if rate['haco'] is None else
               'falsified' if rate['haco'] <= rate['mp'] else 'not falsified')
    out = {'definitions': __doc__.split('Usage:')[0], 'frames': len(res), 'feasibility_rate': rate,
           'per_object': per, 'C2': verdict, 'P3': p3, 'per_frame': res}
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ('definitions', 'per_frame')}, indent=1))


if __name__ == '__main__':
    main()
