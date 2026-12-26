"""Milestone 9 development probe: runs a program on development scenes and saves every camera look (picture, points) it takes, so that see() can be
worked on without running the arm. python3 probes/looks9.py <out dir> <n> <task> <program.py> <seed0> [<task> <program> <seed0> ...]   (4 at a time, smooth robot)"""
import os
import sys
from multiprocessing import Pool
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, H)
os.environ.setdefault('MUJOCO_GL', 'egl')


def one(a):
    import numpy as np
    task, prog, seed, out = a
    import harness4
    from smooth6 import SmoothRobot
    name = os.path.splitext(os.path.basename(task))[0]
    k = [0]

    class R(SmoothRobot):
        def look(self, *b):
            rgb, P = super().look(*b)
            np.savez_compressed(f'{out}/{name}_{seed}_{k[0]}.npz', rgb=rgb, P=P)
            k[0] += 1
            return rgb, P
    if task.startswith('kit:') and task != 'kit:rack':
        import programs.harness as K
        K.Robot, name = R, task[4:]
        r = K.run_trial(name, seed, program=prog, strict=True, diagnostics=False, api='v2')
    else:
        harness4.Robot = R
        name = name.replace('kit:', '')
        r = harness4.run_trial(task, seed, prog, time_limit=None, wall_limit=None)
    return seed, r['success'], r['failure'], k[0]


if __name__ == '__main__':
    out, n = sys.argv[1], int(sys.argv[2])                       # then: <task> <program> <seed0> per task
    os.makedirs(out, exist_ok=True)
    jobs = [(t, os.path.abspath(p), int(s0) + i, out) for t, p, s0 in zip(*[iter(sys.argv[3:])] * 3) for i in range(n)]
    with Pool(4, maxtasksperchild=1) as pool:
        for x in pool.imap_unordered(one, jobs):
            print(*x, flush=True)
