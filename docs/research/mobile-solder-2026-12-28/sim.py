"""Runs cart and arm together. This is the only place where both meet, and it passes nothing between them: the cart gets its wheels and gyro, the arm its encoders, camera and spring.
python3 sim.py <layout> <out dir> [--until s] [--save_views] [--shake 1 --arm 2]      truth (where the seams and the tip really are) is used only for the score, after or beside the run."""
import argparse
import json
import os
import time
import warnings

import cv2
import mujoco
import numpy as np

import scene
from arm import ArmController, H, HZ, W
from cart import CartController, ideal_speed

warnings.simplefilter('ignore')
V_TIP = 0.020


def add_beads(sc, beads, near=None, r=.0024):
    """Solder already laid: silver capsules on the panel, drawn (not simulated). beads: (n, 3) x, y, new run?"""
    if len(beads) < 2:
        return
    B = beads if near is None else beads[np.maximum(0, len(beads) - near):]
    for a, b in zip(B[:-1], B[1:]):
        if b[2] or sc.ngeom >= sc.maxgeom:
            continue
        g = sc.geoms[sc.ngeom]
        mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_CAPSULE, np.zeros(3), np.zeros(3), np.eye(3).ravel(), np.array([.86, .88, .90, 1], np.float32))
        mujoco.mjv_connector(g, mujoco.mjtGeom.mjGEOM_CAPSULE, r, np.array([a[0], a[1], scene.TOP - .0006]), np.array([b[0], b[1], scene.TOP - .0006]))
        g.specular, g.shininess = .8, .7
        sc.ngeom += 1


def dense(P, step=.0005):
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    u = np.arange(0, s[-1] + step / 2, step)
    return np.c_[np.interp(u, s, P[:, 0]), np.interp(u, s, P[:, 1])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('layout', type=int)
    ap.add_argument('out')
    ap.add_argument('--until', type=float, default=1e9)
    ap.add_argument('--fps', type=float, default=10.0, help='camera pictures per second')
    ap.add_argument('--save_views', action='store_true')
    ap.add_argument('--shake', type=float, default=0.0, help='0: the smooth cart of the first film. 1: the rough cart (shake.py); other numbers scale it')
    ap.add_argument('--arm', type=int, default=1, help='1: arm.py, camera only. 2: arm2.py, camera and motion sensor')
    ap.add_argument('--delay', type=int, default=12, help='rough cart only: steps of 2 ms from a joint command to the servo (UR users report 24-30 ms)')
    ap.add_argument('--skip', type=float, default=0.0, help='for development: the cart starts this many metres further along')
    A = ap.parse_args()
    os.makedirs(A.out, exist_ok=True)
    plan = ideal_speed(scene.seams(None), V_TIP)
    spec, S = scene.build(A.layout, shake=A.shake > 0)
    spec.body('cart').pos[0] = plan['start'] - scene.ARM_ON_CART[0] + A.skip
    m = spec.compile()
    d = mujoco.MjData(m)
    cart = CartController(plan['speed'], plan['distance'] - A.skip)
    if A.arm == 1:
        arm = ArmController(V_TIP)
    else:
        from arm2 import ArmController2
        arm = ArmController2(V_TIP)
    rough = None
    if A.shake:
        from shake import Imu, Shake
        rough = Shake(m, A.layout, size=A.shake)
        wait, imu = [], Imu(m, A.layout)
    g = np.random.default_rng(50 + A.layout)
    qa, va = [m.joint(n).qposadr[0] for n in scene.JOINTS], [m.joint(n).dofadr[0] for n in scene.JOINTS]
    wa, wact = [m.joint(f'wheel{i}').qposadr[0] for i in range(4)], [m.actuator(f'wheel{i}').id for i in range(4)]
    aact = [m.actuator(n).id for n in ('shoulder_pan', 'shoulder_lift', 'elbow', 'wrist_1', 'wrist_2', 'wrist_3')]
    sp, tip, base = m.joint('spring').qposadr[0], m.site('tip').id, m.body('base').id
    d.qpos[qa] = arm.q
    d.ctrl[aact] = arm.q
    mujoco.mj_forward(m, d)
    for _ in range(300):                                                                             # settle on the wheels
        mujoco.mj_step(m, d)
    d.time = 0
    cam = mujoco.Renderer(m, H, W, max_geom=3000)
    opt = mujoco.MjvOption()
    opt.geomgroup[2] = 0                                                                             # the arm's own links are behind the camera: not drawn, three times faster
    gyro = m.sensor('gyro').adr[0]
    n_arm, n_cart, n_cam = round(500 / HZ), round(500 / CartController.HZ), round(500 / A.fps)
    beads, rec, run, k, cost = [], [], 0, 0, dict(render=0., arm=0., phys=0.)
    truth = [dense(P) for P in S]
    allp, which = np.vstack(truth), np.concatenate([[i] * len(P) for i, P in enumerate(truth)])
    from scipy.spatial import cKDTree
    tree = cKDTree(allp)
    views, last_state, T0 = [], '', time.time()
    limit = min(A.until, plan['time'] + 40)
    fault = None
    try:
        while d.time < limit:
            t = d.time
            if k % n_cart == 0:
                cmd = cart.step(t, d.qpos[wa], d.sensordata[gyro + 2] + 2e-4 + g.normal(0, 1e-3))
                d.ctrl[wact] = cmd if rough is None else rough.drive(t, cmd, d.qpos[wa])
            if k % n_cam == 0:
                c0 = time.time()
                cam.update_scene(d, 'wrist', opt)
                cam.scene.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = cam.scene.flags[mujoco.mjtRndFlag.mjRND_REFLECTION] = 0
                add_beads(cam.scene, np.array(beads) if beads else np.zeros((0, 3)), 160)
                rgb = cam.render().copy()
                cam.enable_depth_rendering()
                depth = cam.render().copy()
                cam.disable_depth_rendering()
                rgb = np.clip(rgb + g.normal(0, 2.5, rgb.shape[:2])[..., None], 0, 255).astype(np.uint8)      # sensor noise: 2.5 grey levels, 1 mm depth
                depth = depth + g.normal(0, .001, depth.shape)
                arm.picture(t, rgb, depth, d.qpos[qa])
                if A.save_views:
                    views.append((t, rgb))
                cost['render'] += time.time() - c0
            if k % n_arm == 0:
                c0 = time.time()
                if rough is None:
                    d.ctrl[aact] = arm.step(t, d.qpos[qa].copy(), float(d.qpos[sp]))
                else:
                    if A.arm == 2:
                        arm.motion(imu.read())
                    wait.append((k + A.delay, arm.step(t, d.qpos[qa].copy(), float(d.qpos[sp]))))
                cost['arm'] += time.time() - c0
                if arm.state != last_state:
                    print(f'{t:7.2f} s  {last_state} -> {arm.state}  seams done {len(arm.done)}', flush=True)
                    last_state = arm.state
            if k % 10 == 0:                                                                                # 50 Hz record
                p = d.site_xpos[tip]
                work = arm.state == 'solder' and d.qpos[sp] > .0008
                if work:
                    if not beads or np.hypot(p[0] - beads[-1][0], p[1] - beads[-1][1]) > .002:
                        beads.append((p[0], p[1], 1.0 if not beads or run != len(arm.done) else 0.0))
                        run = len(arm.done)
                dist, i = tree.query(p[:2])
                Rb = d.xmat[m.body('cart').id].reshape(3, 3)
                rec.append(dict(t=t, q=d.qpos.astype(np.float32).copy(), state=arm.state, tip=p.copy(), err=dist, on=int(i), work=work, nb=len(beads), force=500 * float(d.qpos[sp]),
                                base=d.xpos[base].copy(), turn=float(np.arctan2(Rb[1, 0], Rb[0, 0])), est=arm.pose.copy(), estv=arm.vel.copy(), miss=getattr(arm, 'miss', 0.)))
                if arm.state == 'finished' and t - arm.since > 3:
                    break
            c0 = time.time()
            if rough is not None:
                while wait and wait[0][0] <= k:
                    d.ctrl[aact] = wait.pop(0)[1]
                rough.push(t, d)
            mujoco.mj_step(m, d)
            if rough is not None:
                imu.step(d)
            cost['phys'] += time.time() - c0
            k += 1
    except Exception as e:                                                                             # a fault of the arm's controller ends the run, but what was recorded is kept and says so
        import traceback
        traceback.print_exc()
        fault = repr(e)
    # ---- score, with the truth
    wk = [r for r in rec if r['work']]
    e = np.array([r['err'] for r in wk]) * 1000 if wk else np.array([np.nan])
    laid = np.array([r['tip'][:2] for r in wk]) if wk else np.zeros((1, 2))
    cov = [float(np.mean(cKDTree(laid).query(P)[0] < .0015)) for P in truth]
    tt = np.array([r['tip'][:2] for r in wk])
    dv = np.linalg.norm(np.diff(tt, axis=0), axis=1) * 50 * 1000 if len(tt) > 2 else np.array([np.nan])
    b = np.array([r['base'] for r in rec])
    rt = np.array([r['t'] for r in rec])
    mv = rt > 5
    out = dict(layout=A.layout, shake=A.shake, arm=A.arm, fault=fault, sim_s=round(rec[-1]['t'], 1), wall_s=round(time.time() - T0, 1), cost={a: round(v, 1) for a, v in cost.items()}, plan={a: round(v, 4) for a, v in plan.items()},
               seams_m=[round(scene.length(P), 3) for P in S], soldered_share=[round(c, 4) for c in cov], runs=len(arm.done),
               error_mm=dict(median=round(float(np.median(e)), 2), p95=round(float(np.percentile(e, 95)), 2), max=round(float(e.max()), 2)),
               tip_speed_mm_s=dict(median=round(float(np.median(dv)), 1), p5=round(float(np.percentile(dv, 5)), 1), p95=round(float(np.percentile(dv, 95)), 1)),
               force_N=dict(median=round(float(np.median([r['force'] for r in wk])), 2) if wk else None, min=round(min([r['force'] for r in wk], default=0), 2), max=round(max([r['force'] for r in wk], default=0), 2)),
               cart=dict(sideways_mm=round(1000 * float(np.ptp(b[:, 1])), 1), turn_deg=round(float(np.degrees(np.ptp([r['turn'] for r in rec]))), 2), travelled_m=round(float(b[-1, 0] - b[0, 0]), 3)),
               reach_x_mm=[round(1000 * float(v)) for v in (min([r['tip'][0] - r['base'][0] for r in wk], default=0), max([r['tip'][0] - r['base'][0] for r in wk], default=0))])
    json.dump(out, open(f'{A.out}/score.json', 'w'), indent=1)
    np.savez_compressed(f'{A.out}/run.npz', t=rt, q=np.array([r['q'] for r in rec]), state=np.array([r['state'] for r in rec]), tip=np.array([r['tip'] for r in rec]), err=np.array([r['err'] for r in rec]),
                        on=np.array([r['on'] for r in rec]), work=np.array([r['work'] for r in rec]), nb=np.array([r['nb'] for r in rec]), force=np.array([r['force'] for r in rec]), base=b,
                        turn=np.array([r['turn'] for r in rec]), est=np.array([r['est'] for r in rec]), estv=np.array([r['estv'] for r in rec]), beads=np.array(beads) if beads else np.zeros((0, 3)),
                        found=np.vstack([np.c_[P, np.full(len(P), i)] for i, P in enumerate(arm.done)]) if arm.done else np.zeros((0, 3)))
    if views:
        w = cv2.VideoWriter(f'{A.out}/eye.avi', cv2.VideoWriter_fourcc(*'MJPG'), A.fps, (W, H))
        for _, im in views:
            w.write(im[..., ::-1])
        w.release()
        np.savez_compressed(f'{A.out}/eye.npz', t=np.array([t for t, _ in views]), ft=np.array([f[0] for f in arm.film]), H=np.array([f[1] for f in arm.film]),
                            path=np.vstack([np.c_[np.full(len(f[2]), i), f[2]] for i, f in enumerate(arm.film)]), state=np.array([f[3] for f in arm.film]))
    np.savez_compressed(f'{A.out}/map.npz', seam=(255 * np.clip(arm.eye.seam, 0, 1)).astype(np.uint8), seen=arm.eye.sn.astype(np.uint8))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
