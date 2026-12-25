"""Milestone 7: how far does the plate move in the jaws? Reads the simulator's true pose (a diagnostic, after the fact; the program never sees it).
From the end of the grasp's lift to just before the jaws open: largest shift and turn of the plate relative to the hand.
python3 probes/m7_slip.py <task> <program> <seed0> <n> <out.json> [kit|smooth]"""
import json
import os
import sys
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))


def one(a):
    task, prog, seed, kind = a
    import harness4
    from actions import Robot
    from smooth6 import SmoothRobot
    rec, made = [], []

    def robot(rb, *x, **kw):
        r = (SmoothRobot if kind == 'smooth' else Robot)(rb, *x, **kw)
        made.append(r)
        g, b = rb.m.body('gripper').id, rb.m.body('plate').id

        def hook(arm):
            d = arm.d
            Rg = d.xmat[g].reshape(3, 3)
            rec.append((arm.t, Rg.T @ (d.xpos[b] - d.xpos[g]), Rg.T @ d.xmat[b].reshape(3, 3)))
        rb.hooks.append(hook)
        return r
    harness4.Robot = robot
    try:
        res = harness4.run_trial(task, seed, prog, time_limit=60)
    except Exception as e:
        return dict(seed=seed, success=False, failure='crash', error=repr(e)[:200])
    ev = res['log']['events']
    t0 = next((e['t'] for e in ev if e['ev'] == 'pick' and e.get('held')), None)
    t1 = next((e['t'] for e in ev if e['ev'] == 'gap_step' and e.get('name') == 'relaxed'), None)
    out = dict(seed=seed, success=bool(res['success']), failure=res['failure'], friction=round(res['log']['scene']['plate']['friction'], 2),
               mass_g=round(res['log']['scene']['plate']['mass'] * 1000), looks=[(e.get('n'), e.get('lean_deg')) for e in ev if e['ev'] == 'look_held'])
    if t0 is not None:
        t1 = t1 or 1e9
        S = [(p, R) for t, p, R in rec if t0 <= t <= t1 - 0.3]
        p0, R0 = S[0]
        ang = [np.degrees(np.arccos(np.clip((np.trace(R0.T @ R) - 1) / 2, -1, 1))) for p, R in S[::5]]
        out.update(shift_mm=round(max(np.linalg.norm(p - p0) for p, R in S) * 1000, 1), turn_deg=round(max(ang), 1))
    return out


if __name__ == '__main__':
    task, prog, s0, n, dst = sys.argv[1], os.path.abspath(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    kind = sys.argv[6] if len(sys.argv) > 6 else 'smooth'
    with Pool(4, maxtasksperchild=1) as p:
        out = list(p.imap(one, [(task, prog, s, kind) for s in range(s0, s0 + n)]))
    json.dump(out, open(dst, 'w'), indent=0)
    ok = [x for x in out if x['success']]
    print('success', len(ok), '/', len(out), 'failures', [(x['seed'], x['failure'], x.get('shift_mm'), x.get('turn_deg'), x.get('looks')) for x in out if not x['success']])
    for k in ('shift_mm', 'turn_deg'):
        v = [x[k] for x in out if k in x]
        print(k, 'median', np.median(v), 'p90', np.percentile(v, 90), 'max', max(v))
