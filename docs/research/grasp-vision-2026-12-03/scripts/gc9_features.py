"""Hand features shared by GC8 (finger prior) and GC9 (learned grasp-type classifier), computed the same way for
HOGraspNet's annotated hands and for OUR hands (pressure_map dumps). Scale- and translation-free.
  pose (28): 15 bend angles (hand_fit.bend_angles_np; fingertips at hand_fit.TIP_VERT vertices);
             3 spread angles between adjacent fingers' proximal bones (index-middle, middle-ring, ring-pinky);
             thumb metacarpal (CMC -> MCP) vs the volar palm normal (side-signed), radians;
             thumb tip to index / middle / ring / pinky tips and to the palm centre (mean of wrist and 4 MCPs);
             index / middle / ring / pinky tips to the palm centre; distances / |index MCP - wrist|
  contact (20): per part (gc_classify parts: palm, thumb, 4 fingers, 4 proximal): share of the part's vertices within
             10 mm (|signed distance|), and min |signed distance| clipped at 30 mm (in units of 10 mm)
Build mode (HOGraspNet cache, scratch only: derived from HOGraspNet and MANO):
  gc9_features.py HOG_NPZ_DIR MANO_RIGHT.pkl MANO_AUX.npz OUT.npz
  -> per frame: subject, seq (index into seqs), trial, cls (Feix id), obj, sel (>= 3 vertices within 10 mm), pose,
     contact."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from gc_classify import FING, vertex_parts  # noqa: E402
from hand_fit import TIP_VERT, bend_angles_np  # noqa: E402

PARTS = ('palm', 'thumb') + FING + tuple(f + '_prox' for f in FING)
CM = 0.010


def _ang(u, v):
    return np.arctan2(np.linalg.norm(np.cross(u, v), axis=-1), (u * v).sum(-1))


def pose_feats(J, side='r'):
    J = np.asarray(J, float)
    ang = bend_angles_np(J)
    pb = [J[:, b] - J[:, a] for a, b in ((5, 6), (9, 10), (13, 14), (17, 18))]
    spread = np.stack([_ang(pb[i], pb[i + 1]) for i in range(3)], -1)
    n = np.cross(J[:, 5] - J[:, 0], J[:, 17] - J[:, 0]) * (1 if side == 'r' else -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
    thumb_n = _ang(J[:, 2] - J[:, 1], n)[:, None]
    s = np.linalg.norm(J[:, 5] - J[:, 0], axis=-1, keepdims=True) + 1e-12
    pc = J[:, [0, 5, 9, 13, 17]].mean(1)
    d = [np.linalg.norm(J[:, 4] - J[:, t], axis=-1) for t in (8, 12, 16, 20)] + [np.linalg.norm(J[:, 4] - pc, axis=-1)] \
        + [np.linalg.norm(J[:, t] - pc, axis=-1) for t in (8, 12, 16, 20)]
    return np.concatenate([ang, spread, thumb_n, np.stack(d, -1) / s], -1)


def contact_feats(sd, P):
    a = np.abs(np.asarray(sd, float))
    share = np.stack([(a[:, P[k]] <= CM).mean(1) for k in PARTS], -1)
    mind = np.stack([np.minimum(a[:, P[k]].min(1), 0.03) / CM for k in PARTS], -1)
    return np.concatenate([share, mind], -1)


def hand_feats(J, sd, P, side='r'):
    return pose_feats(J, side), contact_feats(sd, P)


def build(npz_dir, pkl, aux, out):
    import gc5_hog as g
    m = g.load_mano(pkl); P = vertex_parts(np.load(aux)); R = {k: [] for k in ('subject', 'seq', 'trial', 'cls', 'obj', 'sel', 'pose', 'contact')}
    seqs = []
    for f in sorted(Path(npz_dir).glob('*.npz')):
        z = np.load(f); n = len(z['frame']); seqs.append(f.stem)
        Js = []
        for i in range(n):
            V, J = g.mano(m, z['rot'][i], z['pose'][i], z['betas'][i])
            for op, vi in TIP_VERT.items():
                J[op] = V[vi]
            Js.append(J)
        sd = z['sd'].astype(float)
        R['pose'].append(pose_feats(np.stack(Js)).astype(np.float32)); R['contact'].append(contact_feats(sd, P).astype(np.float32))
        R['sel'].append((np.abs(sd) <= CM).sum(1) >= 3); R['trial'].append(z['trial']); R['cls'].append(np.full(n, int(z['seq_class'])))
        R['subject'].append(np.full(n, int(z['subject']))); R['obj'].append(np.full(n, int(z['obj']))); R['seq'].append(np.full(n, len(seqs) - 1))
    np.savez_compressed(out, seqs=np.array(seqs), **{k: np.concatenate(v) for k, v in R.items()})
    print('sequences', len(seqs), 'frames', sum(len(x) for x in R['sel']), 'subjects', len(np.unique(np.concatenate(R['subject']))))


if __name__ == '__main__':
    build(*sys.argv[1:5])
