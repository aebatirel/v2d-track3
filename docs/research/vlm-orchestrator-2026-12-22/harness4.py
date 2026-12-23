"""Milestone 4: run one program on one scene of a task that is not in the kit (or, for a parity check, of a kit
task), with the kit's robot, simulation start and program loader imported read-only. The kit is never written.

**Task module contract** (a file `<dir>/<name>.py`, loaded as `sim.<name>` so that it may import the kit's `sim`
modules either way, `from sim.scene import ...` or `from .scene import ...`):
- `sample_scene(rng, cal_err=None)` -> a scene object (a dataclass), deterministic given rng. Include the camera
  pose with its calibration error as the kit's tasks do (`sim.tasks_common.true_camera(rng, cal_err)`), and keep
  the scene's camera in `cam_pos`, `cam_target` if `build` uses `sim.scene.add_cameras`.
- `build(s)` -> a compiled `mujoco.MjModel` with the robot, the table, a camera named `cam`, and the task's bodies
  (`sim.scene.base_spec()` and the kit tasks' `build` functions show how).
- `finish(rb, d, truth, s, log, result, recorder)` -> result: the scoring, the only place that reads the
  simulator's state; `truth(body_name)` -> (position, 3x3 rotation). Keep a failure label the program returned
  (`result['failure']` is not None on entry); else set `result['success']` or a failure label from `FAILURES`, add
  the measurements named in `METRICS`, then `result['log'] = log` and return result (see `sim/rack.py`).
- `FAILURES` (tuple of labels), `METRICS` (tuple of result keys printed per trial), `SETTLE` (s of simulation
  before the program starts, e.g. 0.3), `SKILL` (dict: the `sk` the program gets; {} if the task has none).

Programs get `run(r, sk)` with the documented robot API (`api='v2'`: actions2.Robot2) and return None or a failure
label, as in the kit. `oracle=True` (feasibility checks only, never a model's program): `run(r, sk, truth=truth,
scene=s)` with the raw robot.
"""
import importlib
import importlib.util
import os
import signal
import sys
from dataclasses import asdict

import numpy as np

KIT = os.environ.get('V2D_KIT', '/home/user/aebatirel/so101-home/v2d_demo')
if KIT not in sys.path:
    sys.path.insert(0, KIT)

import sim                                                       # noqa: E402  the kit's package
from actions import Robot, load_skill                            # noqa: E402
from programs.harness import (SETTLE as KIT_SETTLE, PublicRobot, WallLimit, _wall_limit_hit,  # noqa: E402
                              load_program)
from sim.pick_place import HOME                                  # noqa: E402
from sim.tasks_common import start_sim                           # noqa: E402

KIT_TASKS = ('rack',)                                           # kit tasks whose finish has the contract's signature


def task_module(task):
    """'kit:rack' (a kit task, for parity checks) or the path of a task module file."""
    if task.startswith('kit:'):
        return importlib.import_module(f'sim.{task[4:]}')
    path = os.path.abspath(task)
    folder, name = os.path.split(path)
    name = os.path.splitext(name)[0]
    if folder not in sim.__path__:
        sim.__path__.append(folder)
    return importlib.import_module(f'sim.{name}')


def run_trial(task, seed, program, recorder=None, cal_err=None, api='v2', time_limit=None, wall_limit=None,
              diagnostics=False, oracle=False, diag_bodies=(), **opts):
    """diag_bodies (development probes only, never for a model's runs): add each named body's true position and
    tilt to every logged event (the log is then not fit to show a program's writer)."""
    mod = task_module(task)
    kit_name = task[4:] if task.startswith('kit:') else None
    if kit_name and kit_name not in KIT_TASKS:
        raise ValueError(f'kit task {kit_name}: its finish() does not follow the contract; use the kit harness')
    settle = KIT_SETTLE[kit_name] if kit_name else float(mod.SETTLE)
    sk = load_skill(kit_name)['main'] if kit_name else dict(mod.SKILL.get('main', mod.SKILL) if mod.SKILL else {})
    prog = load_program(os.path.abspath(program))
    rng = np.random.default_rng(seed)
    s = mod.sample_scene(rng, cal_err)
    m = mod.build(s)
    result = dict(success=False, failure=None)
    d, rb, cam = start_sim(m, recorder)
    truth = lambda name: (d.xpos[m.body(name).id].copy(), d.xmat[m.body(name).id].reshape(3, 3).copy())
    log = dict(seed=seed, scene=asdict(s), events=[])
    def diag(ev, kw):
        out = {}
        for b in diag_bodies:
            p, R = truth(b)
            out[f'{b}_xyz_mm'] = np.round(p * 1000, 1).tolist()
            out[f'{b}_tilt_deg'] = round(float(np.degrees(np.arccos(np.clip(abs(R[2, 2]), 0, 1)))), 1)
        return out or None

    r = Robot(rb, cam, d, rng, recorder=recorder, events=log['events'], report=result,
              on_event=diag if diag_bodies else None, on_checkpoint=lambda name, kw: None)
    r.time_limit = None if time_limit is None else settle + time_limit
    rb.hold(settle, jaw=HOME[5])
    if wall_limit:
        signal.signal(signal.SIGALRM, _wall_limit_hit)
        signal.setitimer(signal.ITIMER_REAL, wall_limit)
    try:
        rp = r if oracle else PublicRobot(r)
        if api == 'v2':
            from actions2 import Robot2
            rp = Robot2(rp)
        extra = dict(truth=truth, scene=s) if oracle else {}
        result['failure'] = prog.run(rp, sk, **extra, **opts)
    except WallLimit:
        result['failure'] = 'wall_limit'
    except TimeoutError as e:                                    # the simulated-time budget
        if time_limit is None:
            raise
        result['failure'], result['error'] = 'time_limit', repr(e)
    finally:
        if wall_limit:
            signal.setitimer(signal.ITIMER_REAL, 0)
    if result['failure'] is not None:
        result['failure'] = str(result['failure'])[:40]
    return mod.finish(rb, d, truth, s, log, result, recorder)
