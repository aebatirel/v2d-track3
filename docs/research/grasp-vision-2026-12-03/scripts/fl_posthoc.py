"""Step B post-hoc (not pre-registered): the test's TPR / FPR over the whole tau grid (descriptive only; the verdict
uses episode 11's tau), the ratio of each test bad frame, and the error size of those frames.
Usage: python fl_posthoc.py MASKED_V2.json PATHS.json CHECK.json OUT.json"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_fl import GRID, ratios  # noqa: E402

masked, paths, check = [json.load(open(f)) for f in sys.argv[1:4]]
R = ratios(masked)
valid = {(r['episode'], r['object']): r['valid'] for r in check['objects']}
P = {(t['episode'], t['object']): t for t in paths['tracks'] if t['set'] == 'meshtrack_v2'}
rows = []
for key, rk in R.items():
    t = P.get(key)
    if t is None or not t['tracked_adds'] or key[0] == 11 or not valid.get(key, False):
        continue
    bad = set(t['bad_frames'])
    for k, r in rk.items():
        rows.append((key[0], key[1], k, r, k in bad))
pos = [x for x in rows if x[4]]; neg = [x for x in rows if not x[4]]
grid = {str(t): [round(float(np.mean([x[3] < t for x in pos])), 3), round(float(np.mean([x[3] < t for x in neg])), 3)] for t in GRID}
out = {'test_grid_tpr_fpr': grid,
       'bad_frames': [{'ep': e, 'object': o, 'k': k, 'r': round(r, 3)} for e, o, k, r, _ in sorted(pos)],
       'bad_r_quantiles': [round(float(q), 3) for q in np.percentile([x[3] for x in pos], [10, 50, 90])],
       'good_r_quantiles': [round(float(q), 3) for q in np.percentile([x[3] for x in neg], [1, 5, 10, 50])]}
json.dump(out, open(sys.argv[4], 'w'), indent=1)
print(json.dumps({k: out[k] for k in ('test_grid_tpr_fpr', 'bad_r_quantiles', 'good_r_quantiles')}, indent=1))
