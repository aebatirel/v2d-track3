"""Run a program on n scenes with a chosen robot, through the parent's harnesses unchanged (kit programs/harness.py for
mug, lid, slot, pour, rack; harness4.py for tower, drawer, sorter). The robot is swapped in memory before any task
module is imported; lib5, the programs, the scenes and the scoring are the parent's files.

    python3 embodiments/run.py --robot ur5e --task mug --n 20 --seed0 73000 --out results/x [--program p.py]
"""
import argparse
import hashlib
import importlib
import json
import os
import sys
import time
import traceback
from multiprocessing import Pool

os.environ.setdefault('MUJOCO_GL', 'egl')
HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'vlm-orchestrator-2026-12-22')
KIT = os.environ.get('V2D_KIT', '/home/user/aebatirel/so101-home/v2d_demo')
SEALED = os.path.abspath(os.path.join(HERE, '../../../../sealed/m4_tasks'))
sys.path[:0] = [KIT, PARENT, os.path.dirname(HERE)]
KIT_TASKS = ('mug', 'lid', 'slot', 'pour', 'rack')
CFG = {}
NOSLIP = int(os.environ.get('NOSLIP', '0'))          # rack: solver iterations against numerical creep of pinched parts


def _noslip():
    if NOSLIP:                                         # rack only: the kit turns this solver step on there, with 5
        import sim.rack as rack
        build = rack.build

        def build_noslip(s):
            m = build(s)
            m.opt.noslip_iterations = NOSLIP
            return m
        rack.build = build_noslip


def use_robot(name, lib='stock'):
    if lib == 'changed8':                              # lib_changed8/lib5: change 13 (PLAN amendment 16)
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib_changed8'))
    if lib == 'changed7':                              # lib_changed7/lib5: change 12 (PLAN amendment 15)
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib_changed7'))
    if lib == 'changed6':                              # lib_changed6/lib5: change 11 (PLAN amendment 14)
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib_changed6'))
    if lib == 'changed5':                              # lib_changed5/lib5: change 10 (PLAN amendment 10)
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib_changed5'))
    if lib == 'changed4':                              # lib_changed4/lib5: change 9 (PLAN amendment 9)
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib_changed4'))
    if lib == 'changed3':                              # lib_changed3/lib5: change 8 (PLAN amendment 8)
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib_changed3'))
    if lib == 'changed2':                              # lib_changed2/lib5: changes 4 and later (PLAN amendment 7)
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib_changed2'))
    if lib == 'changed':                               # lib_changed/lib5: the parent's lib5 with recorded changes
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'lib_changed'))
    if name == 'so101':
        _noslip()
        return                                         # the stock robot: the control
    import sim.scene
    mod = importlib.import_module(f'embodiments.{name}')
    sim.scene.base_spec = mod.base_spec                # before the task modules bind it
    _noslip()
    import actions2.robot2 as r2
    import programs.harness as h1
    import harness4 as h4
    import lib5                                        # noqa: F401
    for m, kv in mod.profile().items():
        for k, v in kv.items():
            if not hasattr(sys.modules[m], k):
                raise AttributeError(f'{m}.{k} does not exist')
            setattr(sys.modules[m], k, v)
    import numpy as np

    def joints(q, name='q'):                           # Robot2's size check, for this robot's joint vector
        a = np.asarray(q, dtype=float).ravel()
        if a.size != getattr(mod, 'NQ', 7) or not np.all(np.isfinite(a)):
            raise ValueError(f'{name} must be a joint vector of {getattr(mod, 'NQ', 7)} numbers; got {np.shape(q)}')
        return a
    r2.joints = joints
    h1.API_NAMES = h1.API_NAMES | {'postures', 'take_posture', 'room', 'grip_limit', 'push_until', 'plan_turn', 'play_turn'}   # more calls in the contract (arms with a spare joint)
    for h in (h1, h4):
        h.start_sim, h.Robot, h.HOME = mod.start_sim, mod.ROBOT, mod.home_vector()


def one(seed):
    t = time.time()
    try:
        use_robot(CFG['robot'], CFG['lib'])
        if CFG['task'] in KIT_TASKS:
            from programs.harness import run_trial
            r = run_trial(CFG['task'], seed, program=CFG['program'], strict=True, time_limit=CFG['time_limit'],
                          wall_limit=300, diagnostics=False, api='v2')
        else:
            import harness4
            r = harness4.run_trial(CFG['task'] if CFG['task'].endswith('.py') else os.path.join(SEALED, CFG['task'] + '.py'), seed, CFG['program'],
                                   time_limit=CFG['time_limit'], wall_limit=300)
    except Exception as e:                             # crashes are failures, never hidden
        r = dict(success=False, failure='crash', error=repr(e), traceback=traceback.format_exc()[-2500:], log={})
    r['seed'], r['wall_s'] = seed, round(time.time() - t, 1)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--robot', required=True)
    ap.add_argument('--task', required=True)
    ap.add_argument('--program')
    ap.add_argument('--lib', choices=('stock', 'changed', 'changed2', 'changed3', 'changed4', 'changed5', 'changed6', 'changed7', 'changed8'), default='stock')
    ap.add_argument('--n', type=int, default=20)
    ap.add_argument('--seed0', type=int, required=True)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--time_limit', type=float, default=60)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    assert 70000 <= a.seed0 < 80000, 'seeds 70000-79999 only (PLAN.md)'
    if a.task.endswith('.py'):                         # a task module by path (harness4.py's contract)
        a.task = os.path.abspath(a.task)
        assert a.program, 'a task given by path needs --program'
    prog = os.path.abspath(a.program or os.path.join(PARENT, 'programs5', a.task + '.py'))
    CFG.update(robot=a.robot, lib=a.lib, task=a.task, program=prog, time_limit=a.time_limit)
    os.makedirs(a.out, exist_ok=True)
    sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16]
    t0, res = time.time(), []
    with Pool(min(a.workers, a.n), maxtasksperchild=None) as p, open(os.path.join(a.out, 'trials.jsonl'), 'w') as f:
        for r in p.imap_unordered(one, range(a.seed0, a.seed0 + a.n)):
            res.append(r)
            f.write(json.dumps(r, default=str) + '\n')
            f.flush()
            nums = ' '.join(f'{k} {v}' for k, v in r.items() if isinstance(v, (int, float)) and
                            k not in ('success', 'seed', 'wall_s'))
            print(f"seed {r['seed']}: {'OK' if r['success'] else r['failure']}  {nums} {r.get('error', '')}"[:230],
                  flush=True)
    from sim.tasks_common import wilson
    k, n = sum(bool(r['success']) for r in res), len(res)
    fails = {}
    for r in res:
        if not r['success']:
            fails[str(r['failure'])] = fails.get(str(r['failure']), 0) + 1
    st = sorted(r['sim_time_s'] for r in res if r.get('sim_time_s') is not None)
    code = {'program': sha(prog), 'lib5': sha(os.path.join(PARENT if a.lib == 'stock' else os.path.join(os.path.dirname(HERE), 'lib_' + a.lib), 'lib5/__init__.py'))}
    if a.robot != 'so101':
        code['layer'] = sha(os.path.join(HERE, a.robot + '.py'))
        code['twofinger'] = sha(os.path.join(HERE, 'twofinger.py'))
        if os.path.exists(os.path.join(HERE, a.robot + '_place.json')):
            code['place'] = sha(os.path.join(HERE, a.robot + '_place.json'))
    if a.robot == 'ur5e':
        code['pads'] = os.environ.get('UR_PADS', 'menagerie')
    s = dict(robot=a.robot, lib=a.lib, task=a.task, n=n, successes=k, wilson95=wilson(k, n), failures=fails,
             sim_time_s_median=st[len(st) // 2] if st else None, wall_s_total=round(time.time() - t0, 1),
             seed0=a.seed0, program=os.path.relpath(prog, PARENT), sha256_16=code, noslip=NOSLIP or 'kit')
    json.dump(s, open(os.path.join(a.out, 'summary.json'), 'w'), indent=1)
    print(json.dumps(s))


if __name__ == '__main__':
    main()
