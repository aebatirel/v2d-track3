"""Occluder-arrival anchor (N2c, stepN2c_prereg.md, 2026-12-06). INFERENCE SIDE ONLY.

Inputs: our track (perc2 poses.npz: world_T_cam, cam_T_<object>), our MediaPipe hands in the same world (hands.npz:
joints_<side>, measured_<side>), our library meshes. Nothing here reads mocap or the episode parquet.

Problem (ep 11, results/n2b-B-20261206): while one object (the occluder B) is lowered into or onto another (A), A's
track slides with B. A hand may touch A the whole time (ep 11: the left hand steadies the blue cup), so "no hand on A"
cannot gate a fix. What separates a real carry: the hand that touches A moves with A's surface under it.

Rule (constants fixed in the pre-registration):
- contact(A, B, k): the smallest distance between 600 surface samples of A and of B (tracked poses) <= NEAR_CM.
- Arrival of B at A at frame k0: contact at k0, no contact on each of the APART frames before k0, and A still over the
  STILL frames before k0 (centroid within STILL_MM and rotation within STILL_DEG of A's pose at k0 - 1).
- Anchor: from k0 on, A's world pose is held at its tracked pose at k0 - 1 (P*).
- Release (first of):
  (a) B leaves: no contact between B (tracked) and A at P* for LEAVE consecutive frames; released at the first of them.
  (b) a hand carries A: a measured hand whose joints come within HAND_CM of A at P*; at its first such frame b the
      joints within HAND_CM and their nearest A samples are recorded. At a later frame k with that hand measured:
      da = displacement of those samples carried by A's TRACKED pose from b to k, dh = displacement of the mean of those
      joints from b to k. If |da| >= CARRY_CM and |dh - da| <= CARRY_TOL * |da|, the hand moves with A's track: release
      from frame b on (A's track is used again from b).
- An object can be anchored again after a release (new arrival).
Usage: python anchor_occluded.py POSES.npz HANDS.npz LIB_DIR OUT_POSES.npz OUT_LOG.json"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot

NEAR_CM, APART, STILL, STILL_MM, STILL_DEG = 1.0, 5, 10, 5.0, 3.0
LEAVE, HAND_CM, CARRY_CM, CARRY_TOL = 5, 3.0, 2.0, 0.5
SIDES = ('left', 'right')


def apply(T, X):
    return X @ T[:3, :3].T + T[:3, 3]


def main():
    poses, hands, lib, outp, outl = sys.argv[1:6]
    P = np.load(poses); H = np.load(hands)
    names = [k[6:] for k in P.files if k.startswith('cam_T_')]
    T = len(P['world_T_cam'])
    W = P['world_T_cam'].astype(float)
    O = {n: np.stack([W[k] @ P[f'cam_T_{n}'][k].astype(float) for k in range(T)]) for n in names}
    S = {n: np.asarray(trimesh.sample.sample_surface(trimesh.load(Path(lib) / f'{n}.glb', force='mesh'), 600, seed=0)[0])
         for n in names}
    TH = min(T, len(H['joints_left']))
    J = {s: H[f'joints_{s}'][:TH].astype(float) for s in SIDES}
    M = {s: np.zeros(T, bool) for s in SIDES}
    for s in SIDES:
        M[s][:TH] = H[f'measured_{s}'][:TH].astype(bool)

    def dmin(Ta, a, Tb, b):
        return cKDTree(apply(Ta, S[a])).query(apply(Tb, S[b]))[0].min() * 100

    contact = {(a, b): np.array([dmin(O[a][k], a, O[b][k], b) <= NEAR_CM for k in range(T)])
               for a in names for b in names if a != b}
    new = {n: O[n].copy() for n in names}
    log = {'constants': dict(NEAR_CM=NEAR_CM, APART=APART, STILL=STILL, STILL_MM=STILL_MM, STILL_DEG=STILL_DEG, LEAVE=LEAVE,
                             HAND_CM=HAND_CM, CARRY_CM=CARRY_CM, CARRY_TOL=CARRY_TOL), 'frames': T, 'anchors': []}
    for a in names:
        k = STILL
        while k < T:
            arr = [b for b in names if b != a and contact[(a, b)][k] and not contact[(a, b)][max(0, k - APART):k].any()]
            if not arr or k < APART:
                k += 1; continue
            ref = O[a][k - 1]; win = O[a][k - STILL:k]
            dmm = np.linalg.norm(win[:, :3, 3] - ref[:3, 3], axis=1).max() * 1000
            ddeg = max(np.degrees(Rot.from_matrix(ref[:3, :3].T @ w[:3, :3]).magnitude()) for w in win)
            if dmm > STILL_MM or ddeg > STILL_DEG:
                k += 1; continue
            b = arr[0]; k0 = k; end, why, rel_from = T, 'episode end', None
            off, base = 0, {}
            for f in range(k0, T):
                off = 0 if dmin(ref, a, O[b][f], b) <= NEAR_CM else off + 1
                if off >= LEAVE:
                    end, why = f - LEAVE + 1, 'occluder left'; break
                carried = False
                for s in SIDES:
                    if not M[s][f]:
                        continue
                    tree = cKDTree(apply(ref, S[a]))
                    if s not in base:
                        dd, ii = tree.query(J[s][f])
                        near = dd * 100 <= HAND_CM
                        if near.any():
                            base[s] = (f, np.flatnonzero(near), ii[near])
                        continue
                    fb, jn, si = base[s]
                    pa_b = apply(O[a][fb], S[a][si]); pa_k = apply(O[a][f], S[a][si])
                    da = (pa_k - pa_b).mean(0); dh = J[s][f][jn].mean(0) - J[s][fb][jn].mean(0)
                    if np.linalg.norm(da) * 100 >= CARRY_CM and np.linalg.norm(dh - da) <= CARRY_TOL * np.linalg.norm(da):
                        carried = True; end, why, rel_from = fb, f'carried by {s} hand (seen at {f})', fb
                        break
                if carried:
                    break
            for f in range(k0, end):
                new[a][f] = ref
            log['anchors'].append(dict(object=a, occluder=b, start=k0, end=end, frames=end - k0, release=why))
            k = max(end, k0 + 1)
    out = {'world_T_cam': P['world_T_cam']}
    for n in names:
        out[f'cam_T_{n}'] = np.stack([np.linalg.inv(W[k]) @ new[n][k] for k in range(T)]).astype(P[f'cam_T_{n}'].dtype)
    for k in P.files:
        if k not in out:
            out[k] = P[k]
    np.savez(outp, **out)
    json.dump(log, open(outl, 'w'), indent=1)
    print(json.dumps(log['anchors']))


if __name__ == '__main__':
    main()
