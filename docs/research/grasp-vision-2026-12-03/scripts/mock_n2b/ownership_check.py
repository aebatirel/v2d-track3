"""CPU check of MASK_OTHERS's pixel ownership (the same own_drop as perc2.py) on ep 11, frames 20-136, vs the plain
stack_split.drop_map. Other object at its pass-1 (tracked) pose; the blue cup's own pose frozen at frame 60 from frame
60 on (DIAGNOSTIC assumption: mocap shows it does not move), its tracked pose before."""
import sys, json, numpy as np, trimesh
sys.path.insert(0, '/home/user/v2d-track3/pipeline'); sys.path.insert(0, '/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts')
import stack_split
from scipy.ndimage import grey_erosion
from n1b_posthoc import rect_K
G = sys.argv[1]
KR = rect_K(G + '/t3/track_3/public/meta/camera_calibration.json')
P = np.load(G + '/n1f/dl/runs/20261205-n1f-54eb9c4/results/n1f/ep11/poses.npz')
D = np.load(G + '/n2b/depth/cache/depth/public/ep11/depths_fs0.5.npy', mmap_mode='r')
names = ['blue_cup', 'beige_cup']; SC = 4; MARGIN = 0.005
R = {n: np.asarray(trimesh.sample.sample_surface(trimesh.load(f'/home/user/v2d-track3/meshes/library_v2/{n}.glb', force='mesh'), 100000, seed=0)[0]) for n in names}
KQ = KR.copy(); KQ[:2] /= SC
cam = lambda n, X: R[n] @ X[:3, :3].T + X[:3, 3]
rows = []
for i in range(20, 137, 4):
    Xb = P['cam_T_blue_cup'][min(i, 60)] if i >= 60 else P['cam_T_blue_cup'][i]
    if i >= 60:   # frozen in the world: camera moves, so carry the frame-60 world pose into frame i
        Xb = np.linalg.inv(P['world_T_cam'][i]) @ P['world_T_cam'][60] @ P['cam_T_blue_cup'][60]
    Xo = P['cam_T_beige_cup'][i]
    H_, W_ = D.shape[1:]; shp = ((H_ + SC - 1) // SC, (W_ + SC - 1) // SC)
    Zo = stack_split.zbuf(cam('beige_cup', Xo), KQ, shp); Zs = stack_split.zbuf(cam('blue_cup', Xb), KQ, shp)
    Zo = grey_erosion(np.where(np.isfinite(Zo), Zo, 1e9), size=3); Zs = grey_erosion(np.where(np.isfinite(Zs), Zs, 1e9), size=3)
    Dq = np.asarray(D[i][::SC, ::SC]); ok = (Dq > 0) & np.isfinite(Dq)
    front = ok & (Dq < Zo - 0.02)
    own = (Zo < 1e8) & (Zo < Zs - MARGIN) & ~front
    plain = (Zo < 1e8) & ~front
    sil = Zs < 1e8
    blue_ev = sil & ok & (np.abs(Dq - Zs) <= 0.01)
    beige_ev = (Zo < 1e8) & ok & (np.abs(Dq - Zo) <= 0.01) & ~blue_ev
    r = {'frame': i, 'blue_evidence_px': int(blue_ev.sum()), 'beige_evidence_px': int(beige_ev.sum()),
         'own_blue_ev_dropped': int((blue_ev & own).sum()), 'plain_blue_ev_dropped': int((blue_ev & plain).sum()),
         'own_beige_ev_kept_in_blue_bbox': 0, 'plain_beige_ev_kept': int((beige_ev & ~plain).sum()), 'own_beige_ev_kept': int((beige_ev & ~own).sum())}
    rows.append(r); print(r)
json.dump(rows, open(G + '/n2b/ownership_check.json', 'w'), indent=1)
