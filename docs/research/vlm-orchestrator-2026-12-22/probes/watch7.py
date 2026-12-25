"""Development probe: run one program on one scene, print every event with the true pose of the named bodies, and save a contact sheet of
frames (a free camera). Never used for a model's program.
python3 probes/watch7.py <task> <program> <seed> <bodies,comma> <out.png> [t0 t1 n azimuth elevation distance x y z] [--robot kit]"""
import json
import os
import sys
import numpy as np
import mujoco
import cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import harness4
from actions import Robot
from smooth6 import SmoothRobot
kit = '--robot' in sys.argv
if kit:
    i = sys.argv.index('--robot')
    del sys.argv[i:i + 2]
task, prog, seed, bodies, png = sys.argv[1:6]
v = [float(x) for x in sys.argv[6:]] + [None] * 9
t0, t1, n, az, el, dist, x, y, z = [b if a is None else a for a, b in zip(v, (0, 60, 20, -100, -20, 0.45, 0.2, -0.05, 0.03))]
n = int(n)
frames, made, W, H = [], [], 480, 360
load0 = harness4.load_program


def robot(rb, *a, **kw):
    r = (Robot if kit else SmoothRobot)(rb, *a, **kw)
    ren = mujoco.Renderer(rb.m, H, W)
    cam = mujoco.MjvCamera()
    cam.azimuth, cam.elevation, cam.distance, cam.lookat = az, el, dist, np.array([x, y, z])
    ts = list(np.linspace(t0, t1, n))

    def hook(arm):
        if ts and arm.t >= ts[0]:
            ts.pop(0)
            ren.update_scene(arm.d, cam)
            f = cv2.cvtColor(ren.render(), cv2.COLOR_RGB2BGR)
            cv2.putText(f, f'{arm.t:.2f}', (8, 28), 0, 0.9, (0, 0, 255), 2)
            frames.append(f)
    rb.hooks.append(hook)
    made.append(r)
    return r


class P:
    @staticmethod
    def run(rp, sk, **kw):
        out = PROG.run(rp, sk, **kw)
        if not kit:
            made[0].flush()
        return out


PROG = load0(os.path.abspath(prog))
harness4.Robot, harness4.load_program = robot, lambda p: P
res = harness4.run_trial(task, int(seed), prog, diag_bodies=[b for b in bodies.split(',') if b], time_limit=120)
for e in res['log']['events']:
    e.pop('parts', None)
    print(json.dumps(e, default=str)[:330])
print({k: a for k, a in res.items() if k != 'log'})
if frames:
    c = 5
    while len(frames) % c:
        frames.append(np.zeros_like(frames[0]))
    cv2.imwrite(png, np.vstack([np.hstack(frames[i:i + c]) for i in range(0, len(frames), c)]))
