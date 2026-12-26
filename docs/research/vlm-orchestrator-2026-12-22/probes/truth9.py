"""Development probe (reads ground truth, never part of a program): one scene, with bodies' true place (mm) and turn (deg) printed at every logged event.
python3 probes/truth9.py <task> <program> <seed> <body,body> [event,event ...]      (events: only these; the turn is about the vertical)"""
import os, sys
os.environ.setdefault('MUJOCO_GL', 'egl')
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import numpy as np
import harness4
from smooth6 import SmoothRobot
task, prog, seed, bodies = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4].split(',')
only = set(sys.argv[5].split(',')) if len(sys.argv) > 5 else None
for m in ('m4', 'm5', 'm8'):
    p = os.path.join(HERE, f'../../../sealed/{m}_tasks/{task}.py')
    task = os.path.abspath(p) if os.path.exists(p) else task


def robot(rb, cam, d, rng, **kw):
    import mujoco
    def diag(ev, k):
        if only and ev not in only:
            return None
        out = []
        for b in bodies:
            i = mujoco.mj_name2id(rb.m, mujoco.mjtObj.mjOBJ_BODY, b)
            R = d.xmat[i].reshape(3, 3)
            out.append(f'{b} {np.round(d.xpos[i] * 1000, 1).tolist()} {np.degrees(np.arctan2(R[1, 0], R[0, 0])):.1f} deg')
        s = ' '.join(f'{a}={v}' for a, v in k.items() if a != 'parts')[:260]
        print(f'{r.t:6.1f} {ev} {s}\n          TRUE ' + ' | '.join(out), flush=True)
    kw['on_event'] = diag
    r = SmoothRobot(rb, cam, d, rng, **kw)
    return r


harness4.Robot = robot
out = harness4.run_trial(task if task.endswith('.py') else 'kit:' + task, seed, prog, time_limit=60, wall_limit=600)
print({k: v for k, v in out.items() if k != 'log'})
print({k: (np.round(v, 4).tolist() if isinstance(v, (float, list)) else v) for k, v in out['log']['scene'].items()})
