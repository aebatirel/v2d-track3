"""Milestone 4: run a program on n scenes of a task outside the kit (harness4.py), in parallel; writes
<out>/trials.jsonl and <out>/summary.json in the kit's format (sim/run_trials.py).

    MUJOCO_GL=egl python3 run_trials4.py --task <dir>/<name>.py --program <prog.py> --n 20 --seed0 95100 \
        --workers 4 --out <dir> [--oracle] [--time_limit 60] [--wall_limit 180]
    --task kit:rack   the kit's rack task through this harness (parity check)
"""
import argparse
import json
import os
import sys
import time
import traceback
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CFG = {}


def one(seed):
    import harness4
    t = time.time()
    try:
        r = harness4.run_trial(CFG['task'], seed, CFG['program'], api=CFG['api'], time_limit=CFG['time_limit'],
                               wall_limit=CFG['wall_limit'], oracle=CFG['oracle'])
    except Exception as e:                                       # report crashes as failures, never hide them
        r = dict(success=False, failure='crash', error=repr(e), traceback=traceback.format_exc()[-2000:], log={})
    r['seed'], r['wall_s'] = seed, round(time.time() - t, 1)
    return r


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    c = (k + z * z / 2) / (n + z * z)
    h = z * (k * (n - k) / n + z * z / 4) ** 0.5 / (n + z * z)
    return [round(c - h, 4), round(c + h, 4)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--task', required=True)
    ap.add_argument('--program', required=True)
    ap.add_argument('--n', type=int, default=20)
    ap.add_argument('--seed0', type=int, required=True)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--out', required=True)
    ap.add_argument('--oracle', action='store_true', help='ground-truth feasibility oracle (never a model program)')
    ap.add_argument('--api', default='v2')
    ap.add_argument('--time_limit', type=float, default=60)
    ap.add_argument('--wall_limit', type=float, default=180)
    a = ap.parse_args()
    CFG.update(task=a.task if a.task.startswith('kit:') else os.path.abspath(a.task),
               program=os.path.abspath(a.program), api=a.api, time_limit=a.time_limit, wall_limit=a.wall_limit,
               oracle=a.oracle)
    import harness4
    mod = harness4.task_module(CFG['task'])
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    res = []
    with Pool(min(a.workers, a.n)) as p, open(os.path.join(a.out, 'trials.jsonl'), 'w') as f:
        for r in p.imap_unordered(one, range(a.seed0, a.seed0 + a.n)):
            res.append(r)
            f.write(json.dumps(r, default=str) + '\n')
            f.flush()
            print(f"seed {r['seed']}: {'OK' if r['success'] else r['failure']}  "
                  + ' '.join(f'{k} {r.get(k)}' for k in getattr(mod, 'METRICS', ())), flush=True)
    k, n = sum(bool(r['success']) for r in res), len(res)
    labels = tuple(getattr(mod, 'FAILURES', ())) + ('crash', 'wall_limit', 'time_limit')
    summ = dict(n=n, successes=k, success_rate=round(k / n, 4) if n else None, wilson95=wilson(k, n),
                failures={c: sum(r['failure'] == c for r in res) for c in labels if any(r['failure'] == c for r in res)},
                other_failures=sorted({str(r['failure']) for r in res if not r['success'] and r['failure'] not in labels}),
                wall_s_total=round(time.time() - t0, 1), workers=a.workers, config=dict(CFG, seed0=a.seed0))
    json.dump(summ, open(os.path.join(a.out, 'summary.json'), 'w'), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == '__main__':
    main()
