"""Milestone 7 probe (development scenes only): push() to a free point and turn() by an angle, on parts of the existing tasks, scored with
the true poses after the program has returned.
python3 probes/primitives7.py push <task> <body> <kind> <seed0> <n>   |   python3 probes/primitives7.py turn <seed0> <n>"""
import os
import sys
import numpy as np
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import harness4                                            # noqa: E402
import lib6                                                # noqa: E402
from smooth6 import SmoothRobot                            # noqa: E402
from actions2 import Robot2                                # noqa: E402
from harness4 import PublicRobot                           # noqa: E402
from sim.pick_place import HOME                            # noqa: E402

SEALED = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'sealed')


def start(task, seed):
    for m in ('m4', 'm5'):
        p = os.path.abspath(f'{SEALED}/{m}_tasks/{task}.py')
        if os.path.exists(p):
            break
    else:
        p = f'kit:{task}'
    mod = harness4.task_module(p)
    rng = np.random.default_rng(seed)
    s = mod.sample_scene(rng, None)
    m = mod.build(s)
    d, rb, cam = harness4.start_sim(m, None)
    ev = []
    r = SmoothRobot(rb, cam, d, rng, recorder=None, events=ev, report={}, on_event=None, on_checkpoint=lambda *a: None)
    r.time_limit = None
    rb.hold(0.3, jaw=HOME[5])
    return s, m, d, Robot2(PublicRobot(r)), ev, r          # the program's view of the robot, and the robot itself


def pose(m, d, body):
    b = m.body(body).id
    R = d.xmat[b].reshape(3, 3)
    return d.xpos[b].copy(), float(np.arctan2(R[1, 0], R[0, 0])), float(np.degrees(np.arccos(np.clip(R[2, 2], -1, 1))))


def do_push(task, body, kind, seed):
    s, m, d, r, ev, raw = start(task, seed)
    g = np.random.default_rng(seed + 7)
    sc = lib6.see(r)
    p0, _, _ = pose(m, d, body)
    part = sc.find(kind, near=p0[:2]) if kind != 'any' else min(sc.parts, key=lambda p: np.linalg.norm(p.center - p0[:2]))
    if part is None:
        return 'not seen'
    for _ in range(40):                                    # a goal 3-7 cm on, away from the base or sideways, on the table's reach
        a = np.arctan2(*part.center[::-1]) + g.uniform(-1.4, 1.4)
        goal = part.center + g.uniform(0.03, 0.07) * np.array([np.cos(a), np.sin(a)])
        if 0.12 < np.hypot(*goal) < 0.25 and lib6._spot_room(r, part, goal)[0] > 0.01:
            break
    else:
        return 'no goal'
    seen0 = part.center.copy()
    out, why = lib6.push(r, part, to=goal)
    raw.flush()
    raw.hold(0.3)
    p1, _, tilt = pose(m, d, body)
    err = np.linalg.norm((p1[:2] - p0[:2]) - (goal - seen0)) * 1000        # the camera's constant offset taken out
    return dict(far_mm=round(float(np.linalg.norm(goal - seen0)) * 1000), err_mm=round(float(err), 1), tilt=round(tilt, 1),
                pushes=sum(e['ev'] == 'push' for e in ev), why=None if why is None else f'{why}: {getattr(why, "detail", "")}'[:260],
                t=round(r.t, 1))


def do_turn(seed):
    s, m, d, r, ev, raw = start('stove', seed)
    g = np.random.default_rng(seed + 7)
    k = lib6.see(r).find('knob')
    if k is None:
        return 'not seen'
    a0 = pose(m, d, 'knob')[1]
    a = float(g.uniform(0.4, 2.2) * g.choice([-1, 1]))
    out, why = lib6.turn(r, k, angle=a)
    raw.flush()
    raw.hold(0.3)
    got = float(np.unwrap([0, pose(m, d, 'knob')[1] - a0])[1])
    got = min((got + 2 * np.pi * j for j in (-1, 0, 1)), key=lambda x: abs(x - a))
    return dict(ask_deg=round(np.degrees(a)), err_deg=round(float(np.degrees(got - a)), 1), t=round(r.t, 1),
                why=None if why is None else f'{why}: {getattr(why, "detail", "")}'[:260])


if __name__ == '__main__':
    if sys.argv[1] == 'push':
        task, body, kind, s0, n = sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
        for seed in range(s0, s0 + n):
            print(task, body, seed, do_push(task, body, kind, seed), flush=True)
    else:
        for seed in range(int(sys.argv[2]), int(sys.argv[2]) + int(sys.argv[3])):
            print('turn', seed, do_turn(seed), flush=True)
