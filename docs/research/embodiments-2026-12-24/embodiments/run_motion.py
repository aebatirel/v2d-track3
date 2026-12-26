"""run.py with the motion measured at every tick from the program's start to its end (definitions of the parent's
run_trials6.py). --robot ur5e | ur5e_smooth | so101; other arguments as run.py."""
import gc
import os
import sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run                                                       # noqa: E402

V_STILL, STOP_S = 0.01, 0.12


def motion(X, C, dt):
    if len(X) < 3:
        return {}
    v = np.linalg.norm(np.diff(X, axis=0), axis=1) / dt
    e = np.flatnonzero(np.diff(np.r_[False, v < V_STILL, False].astype(int)))
    runs = [(a, b) for a, b in zip(e[::2], e[1::2]) if (b - a) * dt >= STOP_S]
    dq = np.diff(C, axis=0) / dt
    return dict(stop_list=[(round(a * dt, 2), round((b - a) * dt, 2)) for a, b in runs], motion_s=round(len(X) * dt, 2),
                still_s=round(sum(b - a for a, b in runs) * dt, 2), stops=len(runs), path_m=round(float(v.sum() * dt), 3),
                peak_v=round(float(v.max()), 2), peak_dq=round(float(np.abs(dq).max()), 2),
                peak_ddq=round(float(np.abs(np.diff(dq, axis=0)).max() / dt), 1))


def one(seed):
    os.nice(5)
    run.use_robot(run.CFG['robot'], run.CFG['lib'])
    import harness4
    import programs.harness as K
    made, rec = [], []
    Base, load = harness4.Robot, K.load_program

    def robot(*a, **kw):
        made.append(Base(*a, **kw))
        return made[-1]

    def wrapped(path):
        prog = load(path)

        class P:
            @staticmethod
            def run(rp, sk, **kw):
                r = made[0]
                ur = hasattr(r, '_fk')
                hook = (lambda arm: rec.append((arm.d.qpos[:len(arm.a_des)].copy(), arm.a_des.copy()))) if ur else (
                    lambda arm: rec.append((arm.d.qpos[:6].copy(), arm.q_des[:5].copy())))
                r._arm.hooks.append(hook)
                try:
                    out = prog.run(rp, sk, **kw)
                    getattr(r, 'flush', lambda: None)()
                    return out
                finally:
                    r._arm.hooks.remove(hook)
        return P
    for h in (harness4, K):
        h.Robot, h.load_program = robot, wrapped
    keep, run.use_robot = run.use_robot, lambda *a: None         # already done, and Robot is wrapped now
    try:
        out = ONE(seed)
    finally:
        run.use_robot = keep
    if rec and made:
        r = made[0]
        X = [r._fk(q, (0.0, 0.15))[0] if hasattr(r, '_fk') else r._arm.fk(q)[0] for q, _ in rec]
        out['motion'] = motion(np.array(X), np.array([c for _, c in rec]), r._arm.ctrl_dt)
        out['motion'].update(getattr(r, 'stats', {}))
        K = getattr(sys.modules.get('embodiments.twofinger'), 'C', None)
        if getattr(K, 'DDQ_MAX', None) is not None and len(rec) > 3:              # commanded, per joint, as a share of the maker's limit
            dq = np.diff([c for _, c in rec], axis=0) / r._arm.ctrl_dt
            dd = np.abs(np.diff(dq, axis=0)) / r._arm.ctrl_dt / K.DDQ_MAX
            out['motion'].update(v_share=round(float((np.abs(dq) / K.DQ_MAX).max()), 2), a_share=round(float(dd.max()), 1),
                                 a_over_s=round(float((dd > 1).any(1).sum() * r._arm.ctrl_dt), 2))
    made.clear()
    rec.clear()
    gc.collect()
    return out


ONE = run.one
if __name__ == '__main__':
    import functools
    import multiprocessing
    run.one = one
    run.Pool = functools.partial(multiprocessing.Pool)
    _P = multiprocessing.Pool
    run.Pool = lambda n, maxtasksperchild=None: _P(n, maxtasksperchild=1)     # each scene in a fresh process
    run.main()
