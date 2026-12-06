"""Pool the per-episode fresh-split outputs of fresh_run.sh with score_fit.summarise() and verdict() (fit_prereg.md).
Written 2026-12-04 after the pre-registration commit; it changes no definition.
Usage: python merge_fresh.py OUT.json fit_fresh_ep*.json"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_fit import summarise, verdict  # noqa: E402

out, files = sys.argv[1], sys.argv[2:]
H, L, cfgs, eps = [], [], set(), []
for f in files:
    d = json.load(open(f))
    H += d['holds']
    L += d['per_frame']
    cfgs.add(json.dumps(d['cfg'], sort_keys=True))
    eps.append(Path(f).stem.split('_ep')[-1])
assert len(cfgs) == 1, f'mixed settings: {cfgs}'
s = summarise(H, L)
res = {'episodes': sorted(eps, key=int), 'cfg': json.loads(cfgs.pop()), 'summary': s, 'verdict': verdict(s), 'holds': H}
json.dump(res, open(out, 'w'), indent=1)
print(json.dumps({k: res[k] for k in ('episodes', 'cfg', 'summary', 'verdict')}, indent=1))
