"""DIAGNOSTIC (reads mocap): ep 11 blue cup, v2 track. Direction of the error (table normal vs in-plane), height above
the table of our track vs mocap (mocap expressed in our world through the path-metric alignment W), hand heights."""
import sys, json, numpy as np
sys.path.insert(0, '/home/user/v2d-track3/docs/research/grasp-vision-2026-12-03/scripts')
import hand_check as hc
from score_handguard import scan_pts
from score_c1_mano import T_of
from path_metrics import path_errors
import pyarrow.parquet as pq
from pathlib import Path
G = Path(sys.argv[1]); I = json.load(open(G / 'hc/inputs.json'))['11']
names, T, O, S, J, M = hc.load(I['v2'], I['hands'], '/home/user/v2d-track3/meshes/library_v2')
t = np.load(I['table']); n, d0 = t['plane_n'].astype(float), float(t['plane_d'])
rows = pq.read_table(G / 't3/track_3/public/data/chunk-000/episode_000011.parquet', columns=['observation.objects']).column('observation.objects').to_pylist()
res, _ = hc.run(I['v2'], I['hands'], '/home/user/v2d-track3/meshes/library_v2', I['table'])
for o in names:
    print(o, 'rise events', [(e['k0'], e['end'], e['verdict'], e['rises']) for e in res['objects'][o]['rise']])
for o in ['blue_cup', 'beige_cup']:
    pts = scan_pts(G / 't3mesh/track_3/public/mesh', o)
    GT = np.stack([T_of(np.array([x for x in r if x['name'] == o][0]['pose'], float)) for r in rows[:T]])
    W, X, ea, ec = path_errors(O[o], GT, pts)
    c = pts.mean(0)
    Wi = np.linalg.inv(W)
    ours = np.stack([(O[o][k] @ X)[:3, :3] @ c + (O[o][k] @ X)[:3, 3] for k in range(T)])      # our world
    true = np.stack([(Wi @ GT[k])[:3, :3] @ c + (Wi @ GT[k])[:3, 3] for k in range(T)])        # mocap in our world
    e = ours - true; ez = e @ n; exy = np.linalg.norm(e - np.outer(ez, n), axis=1)
    h_o, h_t = (ours @ n + d0) * 100, (true @ n + d0) * 100
    ax = np.stack([O[o][k][:3, :3] @ np.array([0, 0, 1.0]) for k in range(T)])
    bad = np.flatnonzero(ec > 20)
    print(o, 'bad frames', len(bad), bad.min() if len(bad) else None, bad.max() if len(bad) else None)
    print('  normal err mm on bad: median %.1f, in-plane median %.1f' % (np.median(np.abs(ez[bad]) * 1000) if len(bad) else 0, np.median(exy[bad]) * 1000 if len(bad) else 0))
    for k in range(0, T, 6):
        palm = {s: round(float(J[s][k][hc.PALM].mean(0) @ n + d0) * 100, 1) if M[s][k] else None for s in hc.SIDES}
        print('  k%3d ours h %.1f true h %.1f | err %.1f mm (normal %.1f) adds %.1f | palm %s' % (k, h_o[k], h_t[k], ec[k], ez[k] * 1000, ea[k], palm))
