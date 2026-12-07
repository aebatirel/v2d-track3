"""GC check (stepGC_prereg.md): does the --hand_dump rerun reproduce the pressure-map records that G2 / GL read?
Compares, per episode, the rerun's holds and per-frame records with the original file, field by field (numbers to
1e-6 relative), over the keys both sides have. The original runs had ground truth for diagnostics; the rerun has
--gt none, so keys present on one side only (GT diagnostics, timing) are listed, not compared.
Usage: gc_repro.py OUT.json ORIG1.json:RERUN1.json [ORIG2.json:RERUN2.json ...]"""
import json
import sys
from collections import Counter

SKIP = ('fit_seconds',)


def diff(a, b, path, bad, only):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in set(a) | set(b):
            if k in SKIP:
                continue
            if k not in a or k not in b:
                only[f"{path}.{k}:{'orig' if k in a else 'rerun'}"] += 1
            else:
                diff(a[k], b[k], f'{path}.{k}', bad, only)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for x, y in zip(a, b):
            diff(x, y, path + '[]', bad, only)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        if abs(a - b) > 1e-6 * max(1.0, abs(a), abs(b)):
            bad[path] += 1
    elif a != b:
        bad[path] += 1


res = {}
for pair in sys.argv[2:]:
    o, r = pair.split(':'); O, R = json.load(open(o)), json.load(open(r)); bad, only = Counter(), Counter()
    ko = {(h['hand'], h['object'], tuple(h['frames'])): h for h in O['holds']}
    kr = {(h['hand'], h['object'], tuple(h['frames'])): h for h in R['holds']}
    for k in set(ko) & set(kr):
        diff(ko[k], kr[k], 'hold', bad, only)
    fo = {(x['object'], x['k']): x for x in O['per_frame']}; fr = {(x['object'], x['k']): x for x in R['per_frame']}
    for k in set(fo) & set(fr):
        diff(fo[k], fr[k], 'frame', bad, only)
    res[r] = dict(holds_orig=len(ko), holds_rerun=len(kr), holds_common=len(set(ko) & set(kr)),
                  frames_orig=len(fo), frames_rerun=len(fr), frames_common=len(set(fo) & set(fr)),
                  mismatched_fields=dict(bad), one_side_only=dict(only))
    print(r.split('/')[-1], {k: v for k, v in res[r].items() if k != 'one_side_only'})
json.dump(res, open(sys.argv[1], 'w'), indent=1)
