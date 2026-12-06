"""Mesh variants for the mesh-by-tracking test (step 3, step3_prereg.md). Only the geometry changes; the appearance is
held fixed, because perc2 renders grey vertex colours for detection and for FoundationPose. Every variant takes its
vertex colours from library_v2 (nearest library_v2 vertex), in library_v2's object frame.
  v2      library_v2 as it is (the G1 tracking templates; not written here);
  v5mix   our own-track October library_v5 where it exists (blue cup, dust pan, sweeper, rack and pitcher from run
          20261025-lib5-c476e68; beige cup from 20261025-cups-46b8389, the one fused along the re-tracked episode 11);
          library_v2 for the pot, lid and boards, which v5 failed to build;
  obb     the control: library_v2's oriented bounding box (same frame and extents), subdivided to >= 1000 vertices.
The v2 arm uses meshes/library_v2 directly (not copied here).
Usage: python mesh_variants.py LIBRARY_V2_DIR V5_DIR OUT_DIR"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

lib, v5, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
info = {}
for p in sorted(lib.glob('*.glb')):
    n = p.stem
    ref = trimesh.load(p, force='mesh')
    vis = ref.visual.to_color() if hasattr(ref.visual, 'to_color') else ref.visual   # as perc2.load_mesh
    vc = np.asarray(vis.vertex_colors)
    if len(vc) != len(ref.vertices):          # no per-vertex colour: one colour for the whole mesh
        vc = np.tile(vc[:1], (len(ref.vertices), 1))
    kd = cKDTree(ref.vertices)

    def colour(m):
        m.visual = trimesh.visual.ColorVisuals(m, vertex_colors=vc[kd.query(m.vertices)[1]])
        return m

    src = v5 / p.name
    m5 = colour(trimesh.load(src, force='mesh')) if src.exists() else None
    (out / 'v5mix').mkdir(parents=True, exist_ok=True)
    if m5 is not None:
        m5.export(out / 'v5mix' / p.name)
    else:
        shutil.copy(p, out / 'v5mix' / p.name)
    b = ref.bounding_box_oriented.to_mesh()
    while len(b.vertices) < 1000:
        b = b.subdivide()
    b = colour(b)
    (out / 'obb').mkdir(parents=True, exist_ok=True)
    b.export(out / 'obb' / p.name)
    info[n] = {'v5mix_source': 'library_v5' if m5 is not None else 'library_v2',
               'extents_cm': {'v2': np.round(ref.extents * 100, 1).tolist(),
                              'v5mix': np.round((m5 if m5 is not None else ref).extents * 100, 1).tolist(),
                              'obb': np.round(b.extents * 100, 1).tolist()},
               'volume_cm3': {'v2': round(float(ref.volume * 1e6), 1),
                              'v5mix': round(float((m5 if m5 is not None else ref).volume * 1e6), 1),
                              'obb': round(float(b.volume * 1e6), 1)}}
json.dump(info, open(out / 'variants.json', 'w'), indent=1)
print(json.dumps(info, indent=1))
