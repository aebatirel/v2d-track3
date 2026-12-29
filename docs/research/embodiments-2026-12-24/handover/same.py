"""Are two runs of the same scenes the same, event for event? python3 same.py <results a> <results b>   (folders with <task>/trials.jsonl)"""
import json, os, sys
SKIP = {'wall_s', 'wall', 'traceback'}


def strip(x):
    return {k: strip(v) for k, v in x.items() if k not in SKIP} if isinstance(x, dict) else [strip(v) for v in x] if isinstance(x, list) else x


tot = [0, 0]
for t in sorted(os.listdir(sys.argv[1])):
    f = [os.path.join(d, t, 'trials.jsonl') for d in sys.argv[1:3]]
    if not all(os.path.exists(x) for x in f): continue
    A, B = ([strip(json.loads(l)) for l in open(x)] for x in f)
    same = sum(a == b for a, b in zip(A, B)); tot[0] += same; tot[1] += len(A)
    print(f"{t:14s} {sum(a['success'] for a in A)}/{len(A)}  {sum(b['success'] for b in B)}/{len(B)}  identical {same}", [(a.get('failure'), (a.get('error') or '')[:90]) for a in A if not a['success']][:3])
print('identical', tot[0], 'of', tot[1])
