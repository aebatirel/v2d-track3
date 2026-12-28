"""Quick bench for arm2.py on the rough cart, for DEVELOPMENT only: no camera. Instead of pictures the arm gets its true place 60 ms late, ten times a second, with 0.08 mm noise, and the true seam as its path.
It answers one question in seconds: does the arm hold its tip still over the metal while the cart shakes? python3 bench.py <panel> <seconds> [NAME=value ...] (class settings of ArmController2)"""
import sys
import warnings

import mujoco
import numpy as np

import scene
from arm import HZ, rot
from arm2 import ArmController2
from cart import CartController, ideal_speed
from shake import Imu, Shake

warnings.simplefilter('ignore')


def run(layout, seconds, size=1.0, delay=12, verbose=True, **kw):
    plan = ideal_speed(scene.seams(None), .02)
    spec, S = scene.build(layout, shake=True)
    spec.body('cart').pos[0] = plan['start'] - scene.ARM_ON_CART[0]
    m = spec.compile()
    d = mujoco.MjData(m)
    truth, g = [], np.random.default_rng(1)
    b0, cart_id, tip, panel = m.body('base').id, m.body('cart').id, m.site('tip').id, scene.TOP

    def foot():
        R = d.xmat[cart_id].reshape(3, 3)
        o = d.xpos[cart_id] + R @ np.array(scene.ARM_ON_CART)
        c = (panel - o[2]) / R[2, 2]
        th = np.arctan2(R[1, 0], R[0, 0])
        n = R.T @ [0, 0, 1.]                                          # panel's normal seen from the foot
        return np.array([*(o + R[:, 2] * c)[:2], th]), np.array([c, -n[0] / n[2], -n[1] / n[2]])

    class Bench(ArmController2):
        def _trace(self):
            pass
    for k, v in kw.items():
        setattr(Bench, k, v)
    arm = Bench(.02)

    def look(rgb, depth, q, pose):
        p, pl = rgb
        arm.eye.plane = pl if arm.eye.plane is None else arm.eye.plane + arm.eye.gain * (pl + g.normal(0, [1e-4, 5e-4, 5e-4]) - arm.eye.plane)
        return p + g.normal(0, [8e-5, 8e-5, 3e-4]), 1.0
    arm.eye.look, arm.eye._to_pixel = look, lambda *a: np.eye(3)
    qa, wa = [m.joint(n).qposadr[0] for n in scene.JOINTS], [m.joint(f'wheel{i}').qposadr[0] for i in range(4)]
    aact, wact = [m.actuator(n).id for n in ('shoulder_pan', 'shoulder_lift', 'elbow', 'wrist_1', 'wrist_2', 'wrist_3')], [m.actuator(f'wheel{i}').id for i in range(4)]
    d.qpos[qa] = arm.q
    d.ctrl[aact] = arm.q
    for _ in range(300):
        mujoco.mj_step(m, d)
    d.time = 0
    p0, _ = foot()
    toM = lambda P: (np.atleast_2d(P) - p0[:2]) @ rot(p0[2])          # world -> M
    path = toM(S[0])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    u = np.arange(0, s[-1], .003)
    path = np.c_[np.interp(u, s, path[:, 0]), np.interp(u, s, path[:, 1])]
    arm.eye.starts = lambda done, x: [path[0]] if not arm.done else []
    cart, rough, imu = CartController(plan['speed'], plan['distance']), Shake(m, layout, size=size), Imu(m, layout)
    gy, sp = m.sensor('gyro').adr[0], m.joint('spring').qposadr[0]
    wait, rec = [], []
    for k in range(int(seconds * 500)):
        t = d.time
        if k % 10 == 0:
            d.ctrl[wact] = rough.drive(t, cart.step(t, d.qpos[wa], d.sensordata[gy + 2]), d.qpos[wa])
        if k % 50 == 0:
            p, pl = foot()
            arm.picture(t, (np.r_[toM(p[:2])[0], p[2] - p0[2]], pl), None, d.qpos[qa])
        if k % 4 == 0:
            arm.motion(imu.read())
            if arm.state == 'approach' and len(arm.path) == 1:
                arm.path = list(path)
            wait.append((k + delay, arm.step(t, d.qpos[qa].copy(), float(d.qpos[sp]))))
            p, pl = foot()
            tr = np.r_[toM(p[:2])[0], p[2] - p0[2]]
            goal = arm.pf[:2] if arm.pf is not None else np.zeros(2)
            rec.append(np.r_[t, toM(d.site_xpos[tip][:2])[0] - goal, d.site_xpos[tip][2] - panel, 500 * d.qpos[sp], arm.pose - tr, (arm.pl - pl) if arm.pl is not None else np.zeros(3), arm.state == 'solder', arm.vel[:2], tr[:2], arm.pfv[:2] if arm.pf is not None else np.zeros(2)])
        while wait and wait[0][0] <= k:
            d.ctrl[aact] = wait.pop(0)[1]
        rough.push(t, d)
        mujoco.mj_step(m, d)
        imu.step(d)
    R = np.array(rec)
    w = R[:, 11] > 0
    if verbose:
        e, be = 1000 * np.hypot(R[w, 1], R[w, 2]), 1000 * np.hypot(R[w, 5], R[w, 6])
        u = R[:, 16:18] / np.maximum(np.linalg.norm(R[:, 16:18], axis=1), 1e-6)[:, None]
        side = 1000 * np.abs(R[:, 1] * u[:, 1] - R[:, 2] * u[:, 0])[w]
        if not w.any():
            print('never soldered; belief off by mm', (1000 * R[-1, 5:7]).round(2), 'plane', R[-1, 8:11])
        else:
            print(f'panel {layout} {kw}: tip off its plan median {np.median(e):.2f} p95 {np.percentile(e, 95):.2f} max {e.max():.2f}; sideways median {np.median(side):.2f} p95 {np.percentile(side, 95):.2f} max {side.max():.2f} mm | belief of place off median {np.median(be):.2f} p95 {np.percentile(be, 95):.2f} max {be.max():.2f} mm'
                  f' height {1000 * np.abs(R[w, 8]).max():.2f} | push p1 {np.percentile(R[w, 4], 1):.1f} p99 {np.percentile(R[w, 4], 99):.1f} N')
    return R


if __name__ == '__main__':
    run(int(sys.argv[1]), float(sys.argv[2]), **{k: float(v) for k, v in (a.split('=') for a in sys.argv[3:])})
