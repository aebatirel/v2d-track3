"""N1f FP_SEED logic test (CPU). Execs perc2's FP_SEED block with a stand-in FoundationPose whose constructor draws the
diameter as FoundationPose's compute_mesh_diameter(model_pts=mesh.vertices, n_sample=10000) does (np.random.choice
without replacement; diameter = max pairwise distance, here via the convex hull). Checks: seeded constructions repeat
the draw, restore numpy's global state, and do not depend on construction order; unseeded ones keep the old behaviour.
Also prints each library_v2 big mesh's seeded diameter and the two diameters seen in the N1e/step-3 logs for comparison."""
import os, sys, numpy as np, trimesh
from scipy.spatial import ConvexHull
from scipy.spatial.distance import pdist
src = open('/home/user/v2d-track3/pipeline/perc2.py').read()
blk = src[src.index("FP_SEED = os.environ.get('FP_SEED', '')"):src.index('# ---------- frame-0 detection')]
def diam(P):
    h = P[ConvexHull(P).vertices]; return float(pdist(h).max())
class FP:
    def __init__(s, model_pts, model_normals, mesh, scorer, refiner, debug_dir, debug, glctx):
        V = np.asarray(mesh.vertices)
        ids = np.random.choice(len(V), size=min(10000, len(V)), replace=False) if len(V) > 10000 else np.arange(len(V))
        s.diameter = diam(V[ids])
names = ['white_pot', 'water_pitcher', 'plastic_dish_rack', 'white_pot_lid']
meshes = {n: trimesh.load(f'/home/user/v2d-track3/meshes/library_v2/{n}.glb', force='mesh') for n in names}
def env(seed):
    os.environ['FP_SEED'] = seed; L = []
    e = dict(os=os, np=np, FoundationPose=FP, meshes=meshes, scorer=None, refiner=None, glctx=None, OUT='/x', log=lambda *a: L.append(a))
    exec(blk, e); return e, L
ok = True
e, L = env('0'); np.random.seed(123); st0 = np.random.get_state()[1].copy()
a = {n: e['new_est'](n).diameter for n in names}
same_state = np.array_equal(st0, np.random.get_state()[1]); ok &= same_state
b = {n: e['new_est'](n).diameter for n in reversed(names)}
ok &= all(a[n] == b[n] for n in names)
print('seeded: log', L, '| repeat equal', all(a[n] == b[n] for n in names), '| global state restored', same_state)
for n in names:
    print('  %-18s verts %5d  seeded diameter %.5f  full %.5f' % (n, len(meshes[n].vertices), a[n], diam(np.asarray(meshes[n].vertices))))
e, L = env(''); np.random.seed(123); c = e['new_est']('white_pot').diameter; d = e['new_est']('white_pot').diameter
moved = not np.array_equal(st0, np.random.get_state()[1])
draws = {round(e['new_est']('white_pot').diameter, 5) for _ in range(40)}
print('unseeded: log', L, '| global state advanced', moved, '| distinct white_pot diameters in 42 draws', len(draws | {round(c, 5), round(d, 5)}),
      sorted(draws | {round(c, 5), round(d, 5)})[:6])
ok &= moved and L == []
print('PASS' if ok else 'FAIL')
