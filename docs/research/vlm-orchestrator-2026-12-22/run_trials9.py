"""run_trials6.py for library v7 (the program's robot is robot9.Robot9). run_trials4.py with a choice of robot: --robot kit (moves from rest to rest) or smooth (smooth6.py), and the motion
measured at every control tick up to the program's end: time, time standing still, stops, visits home, peak joint speed
and acceleration of the commands. Same scenes, programs and scoring; other arguments as run_trials4.py."""
import gc
import os
import sys
import time
import traceback
import numpy as np
import run_trials4 as T4

KIND = 'smooth'
V_STILL, STOP_S = 0.01, 0.12              # m/s of the TCP (encoders), s


def motion(Q, C, X, dt, home):
    if len(X) < 3:
        return {}
    v = np.linalg.norm(np.diff(X, axis=0), axis=1) / dt
    still = np.r_[False, v < V_STILL, False]
    e = np.flatnonzero(np.diff(still.astype(int)))
    runs = [(a, b) for a, b in zip(e[::2], e[1::2]) if (b - a) * dt >= STOP_S]
    at = np.r_[False, np.abs(Q[:, :5] - home[:5]).max(1) < 0.08, False]
    dq = np.diff(C[:, :5], axis=0) / dt
    return dict(stop_list=[(round(a * dt, 2), round((b - a) * dt, 2)) for a, b in runs],
                motion_s=round(len(X) * dt, 2), still_s=round(sum(b - a for a, b in runs) * dt, 2), stops=len(runs),
                homes=int((np.diff(at.astype(int)) == 1).sum()), path_m=round(float(np.sum(v) * dt), 3),
                peak_dq=round(float(np.abs(dq).max()), 2), peak_ddq=round(float(np.abs(np.diff(dq, axis=0)).max() / dt), 1))


def one(seed):
    os.nice(19)                                              # milestone 5 scores next door against a real-time limit
    import harness4
    from actions import Robot
    from smooth6 import HOME, SmoothRobot
    from robot9 import Robot9
    rec, made = [], []

    def robot(rb, *a, **kw):
        r = (SmoothRobot if KIND == 'smooth' else Robot)(rb, *a, **kw)
        made.append(r)
        return r

    load = harness4.__dict__.setdefault('_load0', harness4.load_program)

    def wrapped(path):
        prog = load(path)

        class P:
            @staticmethod
            def run(rp, sk, **kw):
                r = made[0]
                hook = lambda arm: rec.append((arm.d.qpos[:6].copy(), arm.q_des.copy()))
                r._arm.hooks.append(hook)
                try:
                    out = prog.run(Robot9(rp), sk, **kw)
                    if KIND == 'smooth':
                        r.flush()
                    return out
                finally:
                    r._arm.hooks.remove(hook)
        return P
    harness4.Robot, harness4.load_program = robot, wrapped
    task, c = T4.CFG['task'], T4.CFG
    if task.startswith('kit:') and task[4:] != 'rack':        # these are scored by the kit's own harness
        import programs.harness as K
        K.Robot, K.load_program = robot, wrapped
        t = time.time()
        try:
            out = K.run_trial(task[4:], seed, program=c['program'], strict=True, time_limit=c['time_limit'],
                              wall_limit=c['wall_limit'], diagnostics=False, api=c['api'])
        except Exception as e:                                # report crashes as failures, never hide them
            out = dict(success=False, failure='crash', error=repr(e), traceback=traceback.format_exc()[-2000:], log={})
        out['seed'], out['wall_s'] = seed, round(time.time() - t, 1)
    else:
        out = ONE4(seed)
    if rec and made:
        Q, C = np.array([a for a, _ in rec]), np.array([b for _, b in rec])
        arm = made[0]._arm
        out['motion'] = motion(Q, C, np.array([arm.fk(q)[0] for q in Q]), arm.ctrl_dt, HOME)
        out['motion'].update(getattr(made[0], 'stats', {}))
    rec.clear()
    made.clear()
    gc.collect()                                             # free the scene's renderer now (it is in a cycle)
    return out


ONE4 = T4.one
if __name__ == '__main__':
    if '--robot' in sys.argv:
        i = sys.argv.index('--robot')
        KIND = sys.argv[i + 1]
        del sys.argv[i:i + 2]
    assert KIND in ('kit', 'smooth')
    import multiprocessing
    import harness4                                          # noqa: F401  loaded once, before the workers fork: an
    import smooth6, robot9                                   # noqa: E401,F401  loaded once, before the workers fork: an edit
    T4.one = one
    T4.Pool = lambda n: multiprocessing.Pool(n, maxtasksperchild=1)      # the renderers leak ~0.3 GB per scene
    T4.main()
