"""Probe (milestone 4): where the folded arm's own points appear in the camera's point cloud with no objects on the
table (the robot and the table only), for several camera calibration draws. Prints their extent and writes the
voxel set the library can drop (the robot's own geometry at its home pose; no object information)."""
import json
import sys

import mujoco
import numpy as np

sys.path.insert(0, '/home/user/aebatirel/so101-home/v2d_demo')
from sim.pick_place import HOME                                   # noqa: E402
from sim.scene import add_cameras, base_spec                      # noqa: E402
from sim.tasks_common import look, start_sim, true_camera         # noqa: E402

VOX = 0.004
ROI = (-0.05, 0.45, -0.35, 0.30)
vox = set()
pts = []
for seed in range(12):
    rng = np.random.default_rng(seed)
    cp, ct = true_camera(rng)
    if seed % 2:                                                  # rack's camera aims a little differently
        cp, ct = tuple(np.array(cp) + [0.02, 0, 0]), tuple(np.array(ct) + [0.03, 0.01, 0])
    spec = base_spec()
    add_cameras(spec, cp, ct, 55.0)
    m = spec.compile()
    d, rb, cam = start_sim(m)
    rb.hold(0.3, jaw=HOME[5])
    P = look(cam, d, rng, ROI)[1]
    pts.append(P)
    vox |= {tuple(v) for v in np.floor(P / VOX).astype(int).tolist()}
P = np.vstack(pts)
print('points per look', [len(p) for p in pts])
print('x', P[:, 0].min().round(3), P[:, 0].max().round(3), 'y', P[:, 1].min().round(3), P[:, 1].max().round(3),
      'z', P[:, 2].min().round(3), P[:, 2].max().round(3))
for zc in (0.02, 0.04, 0.06):
    Q = P[P[:, 2] < zc]
    if len(Q):
        print(f'below z {zc}: n {len(Q)} x {Q[:, 0].min():.3f}..{Q[:, 0].max():.3f} y {Q[:, 1].min():.3f}..{Q[:, 1].max():.3f}')
# table-level points (z < TABLE_Z) are the table's own noise above the look's cut, all over the table, not the arm:
# kept in the first version of the mask, they erased real points of parts' floors (rack floor 4.7 mm too high, seed
# 94101). The arm's own low points are within 9 cm of the base, where objects() skips clusters anyway.
TABLE_Z = 0.016
n_all = len(vox)
vox = {v for v in vox if (v[2] + 0.5) * VOX >= TABLE_Z}
json.dump(dict(vox=VOX, cells=sorted(vox), note=f'robot at HOME, no objects, 12 camera draws; voxels below '
               f'z {TABLE_Z} (table noise) dropped'), open(sys.argv[1], 'w'))
print('voxels', len(vox), 'of', n_all, f'(dropped below z {TABLE_Z})')
