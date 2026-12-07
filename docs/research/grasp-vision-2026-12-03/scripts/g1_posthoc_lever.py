"""POST-HOC (2026-12-07, after H13 was falsified). Usage: g1_posthoc_lever.py G_SCRATCH RESEARCH_DIR (reads grasp_spec outputs
in G_SCRATCH/gspec/spec and results/g-20261207/g1_band.json). Scalars only."""
# POST-HOC (after H13 was falsified): is the G1 out-of-band score explained by the grasp's lever (contact centroid to COM)?
import json, glob, sys
import numpy as np
from scipy.stats import spearmanr
G = sys.argv[1]; R = sys.argv[2]
A = {(h['ep'], h['hand'], h['object'], tuple(h['frames'])): h for h in json.load(open(f'{R}/results/g-20261207/g1_band.json'))['holds_A']}
rows = []
for f in sorted(glob.glob(f'{G}/gspec/spec/spec_ep*.json')):
    for s in json.load(open(f))['holds']:
        h = A.get((s['episode'], s['hand'], s['object'], tuple(s['frames'])))
        if h is None or h['n'] < 3 or s['load']['lever_mm'] is None:
            continue
        rows.append((s['episode'], s['hand'], s['object'], s['load']['lever_mm'], h['score'], h['Fmin_med'], s['task_force'], h['bad']))
lev = np.array([r[3] for r in rows]); sc = np.array([r[4] for r in rows]); fm = np.array([r[5] if r[5] is not None else np.nan for r in rows])
print('holds', len(rows))
print('Spearman lever vs out-of-band score:', [round(float(x), 3) for x in spearmanr(lev, sc)])
ok = np.isfinite(fm); print('Spearman lever vs median F_min:', [round(float(x), 3) for x in spearmanr(lev[ok], fm[ok])])
print('median lever: flagged (score > 0.5)', round(float(np.median(lev[sc > 0.5])), 1) if (sc > 0.5).any() else None, 'mm; not flagged', round(float(np.median(lev[sc <= 0.5])), 1), 'mm')
for r in sorted(rows, key=lambda r: -r[3]):
    print(f"ep{r[0]:<3} {r[1]} {r[2]:<16} lever {r[3]:>6} mm  score {r[4]}  Fmed {r[5]}  {r[6]}  untracked {r[7]}")
