"""GC2 option 2 / H-GC5 (stepGC5_prereg.md): the frozen Feix rules (gc_classify.frame_label, UNCHANGED) applied to
HOGraspNet's annotated hands and objects (Cho et al., ECCV 2024; academic use only, data stays in scratch).

Reads, per annotated frame, the dataset's MANO fit (Mesh[0]: mano_trans = global rotation (3), mano_pose (45),
mano_betas (10); hand.mano_scale, hand.mano_xyz_root) and the object's pose (Mesh[0].object_mat) and rebuilds both
exactly as the dataset's own scripts/visualization.py does:
  hand   manopth ManoLayer(side='right', use_pca=False, flat_hand_mean=True, center_idx=0, axis-angle), re-implemented
         in numpy (standard MANO LBS, same kinematic tree, joints in OpenPose order with manopth's fingertip
         vertices [745, 317, 444, 556, 673], centred on the wrist, x 1000), then verts / mano_scale + mano_xyz_root;
  object obj vertices x _OBJECT_SCALE_FIXED[obj-1], homogeneous, @ object_mat.T.
World units are the dataset's (centimetres; checked by `verify`), converted to metres here so that frame_label's
10 mm threshold and hand_fit.ScanN's 2 mm surface sampling apply unchanged. Signed distance: hand_fit.ScanN (surface
samples with face normals), the object mesh placed in the world, as in our pipeline.

The grasp label (class id in the sequence name and in annotations[0].class_id) is NOT read here; gc5_score.py joins it.

Usage:
  gc5_hog.py verify LABELING_DIR OBJ_DIR MANO_RIGHT.pkl MANO_AUX.npz OUT.json [--max_trials N]
      MANO rebuild vs the dataset's world joints (annotations[0].data), units, object scale, the dataset's contact map
      vs our signed distance, frame counts. No labels.
  gc5_hog.py run LABELING_DIR OBJ_DIR MANO_RIGHT.pkl MANO_AUX.npz OUT.json [--contact_mm 10 6 14]
      Per trial: frame_label on every selected frame (prereg frame rule), per-trial majority as gc_classify.main,
      part contact shares; scalars only.
Run with python -I on the downloaded data (paths as arguments)."""
import argparse
import json
import pickle
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent))
from gc_classify import FING, ORDER, frame_label, vertex_parts  # noqa: E402

CAMS = ('mas', 'sub1', 'sub2', 'sub3')
OBJ_SCALE = [1., 1., 1., 1., 0.8296698468, 1., 1., 1., 1., 1., 0.1035083229, 1., 0.6706711338, 1., 1., 0.43, 1., 1., 1.,
             1., 1., 1., 1., 1., 1., 1., 1., 1., 1., 1.]  # HOGraspNet scripts/config.py _OBJECT_SCALE_FIXED
TIPS_R = [745, 317, 444, 556, 673]
REORDER = [0, 13, 14, 15, 16, 1, 2, 3, 17, 4, 5, 6, 18, 10, 11, 12, 19, 7, 8, 9, 20]
SEQ = re.compile(r'^(\d+)_S(\d+)_obj_(\d+)_grasp_(\d+)$')
CM = 0.01  # dataset unit (cm) -> m
CMAP = 0.9  # dataset contact value ~ 10 mm (unlabelled calibration, stepGC5_prereg.md)
PARTS = ('palm', 'thumb') + FING + tuple(f + '_prox' for f in FING)


class _Stub:
    def __init__(self, *a, **k):
        pass

    def __setstate__(self, st):
        self.__dict__.update(st if isinstance(st, dict) else {'state': st})


class _U(pickle.Unpickler):
    def find_class(self, m, n):
        return _Stub if m.startswith('chumpy') else super().find_class(m, n)


def load_mano(pkl):
    d = _U(open(pkl, 'rb'), encoding='latin1').load()
    s = d['shapedirs'].__dict__
    sd = np.asarray(s['a'].__dict__['x']).ravel()[s['idxs']].reshape(s['preferred_shape'])
    kt = np.asarray(d['kintree_table'])
    par = {int(kt[1, i]): int(kt[0, i]) for i in range(1, kt.shape[1])}
    return dict(vt=np.asarray(d['v_template'], float), sd=sd.astype(float), pd=np.asarray(d['posedirs'], float),
                Jr=np.asarray(d['J_regressor'].todense(), float), W=np.asarray(d['weights'], float),
                F=np.asarray(d['f'], int), par=[par.get(i, -1) for i in range(16)])


def rod(a):
    a = np.asarray(a, float).reshape(-1, 3); th = np.linalg.norm(a + 1e-8, axis=1, keepdims=True); k = a / th
    K = np.zeros((len(a), 3, 3)); K[:, 0, 1], K[:, 0, 2], K[:, 1, 0] = -k[:, 2], k[:, 1], k[:, 2]
    K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -k[:, 0], -k[:, 1], k[:, 0]
    s, c = np.sin(th)[:, :, None], np.cos(th)[:, :, None]
    return np.eye(3)[None] + s * K + (1 - c) * K @ K


def mano(m, rot, pose, betas):
    """manopth ManoLayer forward (flat_hand_mean, no PCA, centre_idx 0, no translation): verts (778,3), joints (21,3)
    in OpenPose order, millimetres."""
    R = rod(np.concatenate([rot, pose]))                       # 16 rotations, MANO joint order
    vs = m['vt'] + m['sd'] @ np.asarray(betas, float)
    J = m['Jr'] @ vs
    vp = vs + m['pd'] @ (R[1:] - np.eye(3)).reshape(-1)
    G = np.zeros((16, 4, 4))
    for i in range(16):
        L = np.eye(4); L[:3, :3] = R[i]; p = m['par'][i]
        L[:3, 3] = J[i] - (J[p] if p >= 0 else 0)
        G[i] = L if p < 0 else G[p] @ L
    G2 = G.copy(); G2[:, :3, 3] -= np.einsum('nij,nj->ni', G[:, :3, :3], J)
    T = np.einsum('vn,nij->vij', m['W'], G2)
    V = np.einsum('vij,vj->vi', T[:, :3, :3], vp) + T[:, :3, 3]
    Jt = np.concatenate([G[:, :3, 3], V[TIPS_R]])[REORDER]
    c = Jt[0].copy()
    return (V - c) * 1000, (Jt - c) * 1000


def read_obj(path):
    """Vertex positions and faces (first index of each corner, polygons fanned), as pytorch3d.io.load_obj's verts and
    faces.verts_idx; materials and textures are ignored."""
    V, F = [], []
    for ln in open(path, errors='replace'):
        if ln.startswith('v '):
            V.append([float(x) for x in ln.split()[1:4]])
        elif ln.startswith('f '):
            ix = [int(t.split('/')[0]) for t in ln.split()[1:]]
            ix = [i - 1 if i > 0 else len(V) + i for i in ix]
            F += [[ix[0], ix[k], ix[k + 1]] for k in range(1, len(ix) - 1)]
    return np.asarray(V, float), np.asarray(F, int)


class ObjScan:
    """hand_fit.ScanN's surface sampling (2 mm, 50k-1M samples, seed 0, face normals) on the scaled template mesh, in
    metres; queries are mapped into the template frame by the inverse object pose (signed distance is invariant)."""

    def __init__(self, path, scale):
        msh = trimesh.Trimesh(*read_obj(path), process=False)
        msh.apply_scale(scale * CM)
        n = int(np.clip(msh.area / 0.002 ** 2, 50_000, 1_000_000))
        P, fi = trimesh.sample.sample_surface(msh, n, seed=0)
        self.P, self.N, self.kd = np.asarray(P), np.asarray(msh.face_normals[fi]), cKDTree(np.asarray(P))
        self.ext = msh.extents

    def signed(self, X):
        _, i = self.kd.query(X, workers=-1)
        return np.einsum('...k,...k->...', X - self.P[i], self.N[i])


def obj_pose(mat):
    """object_mat (cm) -> rotation, translation (m), and the rotation's scale / orthogonality error (checked)."""
    M = np.asarray(mat, float); R, t = M[:3, :3], M[:3, 3] * CM
    sv = np.linalg.svd(R, compute_uv=False)
    return R, t, float(sv.max() - 1), float(sv.min() - 1), M[3].tolist()


def trials(lab):
    for sd in sorted(Path(lab).iterdir()):
        mm = SEQ.match(sd.name)
        if not mm:
            continue
        for td in sorted(sd.glob('trial_*')):
            yield sd.name, td, int(mm.group(3))


def frames(td):
    """One annotation per frame number: the first existing camera in the order mas, sub1, sub2, sub3."""
    out = {}
    for cam in CAMS:
        for f in sorted((td / 'annotation' / cam).glob(f'{cam}_*.json')):
            k = int(f.stem.split('_')[-1])
            out.setdefault(k, f)
    return [out[k] for k in sorted(out)]


def hand_world(m, a):
    Mh = a['Mesh'][0]; h = a['hand']
    V, J = mano(m, Mh['mano_trans'][0], Mh['mano_pose'][0], Mh['mano_betas'][0])
    root = np.asarray(h['mano_xyz_root'], float); s = float(h['mano_scale'])
    return (V / s + root) * CM, (J / s + root) * CM, Mh.get('mano_side')


def load(f):
    return json.load(open(f, encoding='utf-8-sig'))


def get_scan(cache, obj_dir, oid):
    if oid not in cache:
        p = next(Path(obj_dir).glob(f'{oid:02d}_*/{oid:02d}_*.obj'))
        cache[oid] = ObjScan(p, OBJ_SCALE[oid - 1])
    return cache[oid]


def sd_frame(scan, a, V):
    R, t, *_ = obj_pose(a['Mesh'][0]['object_mat'])
    return scan.signed((V - t) @ R)  # world -> template frame: R^T (x - t), rows


def verify(a):
    m = load_mano(a.mano); aux = np.load(a.aux)
    out = dict(faces_equal_aux=bool(np.array_equal(m['F'], aux['faces_right'])), trials=0, frames=0)
    jerr, oscale, obot, side, cmap, ext, nfr, perr = [], [], set(), Counter(), [], {}, [], []
    cache = {}
    T = list(trials(a.lab))
    T = T[:: max(1, len(T) // a.max_trials)] if a.max_trials else T
    for seq, td, oid in T:
        F = frames(td); nfr.append(len(F)); out['trials'] += 1
        scan = get_scan(cache, a.obj, oid); ext[oid] = [round(float(x) * 100, 1) for x in scan.ext]
        for f in F:
            d = load(f); V, J, sdside = hand_world(m, d); side[sdside] += 1; out['frames'] += 1
            Jd = np.asarray(d['annotations'][0]['data'][0], float) * CM
            jerr.append(np.linalg.norm(J - Jd, axis=1))
            R, t, e1, e2, bot = obj_pose(d['Mesh'][0]['object_mat']); oscale.append(max(abs(e1), abs(e2))); obot.add(str(bot))
            s = sd_frame(scan, d, V); c = np.asarray(d.get('contact', []), float)
            if len(c) == 778 and c.max() > 0:
                cmap.append(dict(hi=np.abs(s[c >= 0.5]).tolist()[:50] if (c >= 0.5).any() else [],
                                 lo_share10=float(np.mean(np.abs(s[c == 0]) <= 0.010)),
                                 hi_n=int((c >= 0.5).sum()), any_n=int((c > 0).sum())))
            perr.append(float(np.percentile(s, 5)))
    jerr = np.array(jerr) * 1000
    hi = np.concatenate([np.asarray(x['hi']) for x in cmap if x['hi']]) * 1000 if cmap else np.zeros(0)
    out.update(
        hand_side=dict(side),
        joint_err_mm=dict(median=round(float(np.median(jerr)), 3), p95=round(float(np.percentile(jerr, 95)), 3),
                          max=round(float(jerr.max()), 3), per_joint_median=np.round(np.median(jerr, 0), 2).tolist()),
        object_rot_scale_err_max=round(float(max(oscale)), 5), object_mat_bottom_rows=sorted(obot),
        object_extents_cm=ext,
        contact_map=dict(frames_with_map=len(cmap), hi_vertices_absd_mm=dict(
            median=round(float(np.median(hi)), 2) if len(hi) else None,
            p90=round(float(np.percentile(hi, 90)), 2) if len(hi) else None,
            share_le10=round(float(np.mean(hi <= 10)), 3) if len(hi) else None),
            zero_map_vertices_within10_share_median=round(float(np.median([x['lo_share10'] for x in cmap])), 4) if cmap else None,
            hi_n_median=float(np.median([x['hi_n'] for x in cmap])) if cmap else None),
        hand_sd_p5_mm=dict(median=round(float(np.median(perr)) * 1000, 2), p5=round(float(np.percentile(perr, 5)) * 1000, 2)),
        frames_per_trial=dict(median=float(np.median(nfr)), min=int(min(nfr)), max=int(max(nfr))))
    json.dump(out, open(a.out, 'w'), indent=1)
    print(json.dumps(out, indent=1))


def run(a):
    m = load_mano(a.mano); aux = np.load(a.aux); P = vertex_parts(aux); Fc = aux['faces_right'].astype(int)
    assert np.array_equal(m['F'], Fc)
    cache = {}; R = {'args': vars(a), 'trials': {}}
    for seq, td, oid in trials(a.lab):
        scan = get_scan(cache, a.obj, oid); recs = []
        for f in frames(td):
            d = load(f); V, J, side = hand_world(m, d); s = sd_frame(scan, d, V)
            c = np.asarray(d.get('contact', []), float)
            recs.append((V, J, s, c if len(c) == 778 else None, side))
        tr = dict(seq=seq, trial=td.name, obj=oid, n_frames=len(recs), sides=dict(Counter(r[4] for r in recs)))
        # frame selection (prereg): frames where >= MIN_VERTS hand vertices lie within the contact threshold of the
        # object (our own contact definition), at each threshold
        for mm in a.contact_mm:
            cm_ = mm / 1000
            sel = [r for r in recs if (np.abs(r[2]) <= cm_).sum() >= 3]
            L = [frame_label(V, J, s, Fc, P, 'r', cm_) for V, J, s, _, _ in sel]
            tr[f'{mm:g}mm'] = summarize(L, sel, P, cm_)
        # descriptive variant: the dataset's own contact map (vertex value >= CMAP) as the contact set, frames with >= 3
        # such vertices; frame_label is given a pseudo signed distance (0 where in contact, 1 m elsewhere)
        selc = [r for r in recs if r[3] is not None and (r[3] >= CMAP).sum() >= 3]
        Lc = [frame_label(V, J, np.where(c >= CMAP, 0.0, 1.0), Fc, P, 'r', 0.010) for V, J, _, c, _ in selc]
        tr['contact_map'] = summarize(Lc, [(V, J, np.where(c >= CMAP, 0.0, 1.0)) for V, J, _, c, _ in selc], P, 0.010)
        R['trials'][f'{seq}/{td.name}'] = tr
    json.dump(R, open(a.out, 'w'), indent=1)
    print(len(R['trials']), Counter(t['10mm']['coarse'] for t in R['trials'].values()))


def summarize(L, sel, P, cm_):
    if not L:
        return dict(n_frames=0, coarse=None)
    cc = Counter(x[0] for x in L); top = max(ORDER, key=lambda c: (cc.get(c, 0), -ORDER.index(c)))
    cells = Counter(x[2] for x in L if x[0] == top and x[2] is not None)
    touch = {k: round(float(np.mean([(np.abs(r[2][P[k]]) <= cm_).sum() >= 3 for r in sel])), 3) for k in PARTS}
    return dict(n_frames=len(L), coarse=top, coarse_share=round(cc[top] / len(L), 3),
                shares={c: round(cc.get(c, 0) / len(L), 3) for c in ORDER},
                opposition=Counter(x[1] for x in L).most_common(1)[0][0],
                cell=cells.most_common(1)[0][0] if cells else None,
                thumb_abducted_share=round(float(np.mean([x[3] for x in L])), 3),
                vf2_median=float(np.median([x[4] for x in L])), touch=touch)


def main():
    p = argparse.ArgumentParser(); sp = p.add_subparsers(dest='cmd', required=True)
    for name in ('verify', 'run'):
        q = sp.add_parser(name)
        for k in ('lab', 'obj', 'mano', 'aux', 'out'):
            q.add_argument(k)
    sp.choices['verify'].add_argument('--max_trials', type=int, default=0)
    sp.choices['run'].add_argument('--contact_mm', type=float, nargs='+', default=[10.0, 6.0, 14.0])
    a = p.parse_args()
    verify(a) if a.cmd == 'verify' else run(a)


if __name__ == '__main__':
    main()
