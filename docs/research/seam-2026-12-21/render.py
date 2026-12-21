"""Pictures of the setup: the bent-neck tool on a seam and on a pad, posed by the test's own IK (no physics).

Usage: MUJOCO_GL=egl python render.py --v2d-demo <so101-viz>/v2d_demo --out figures
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seam_test as S  # noqa: E402
import mujoco  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

W, H = 900, 680


def scene_model(beta, geoms, seams=(), pads=()):
    spec = S.arm_spec()
    spec.visual.global_.offwidth, spec.visual.global_.offheight = W, H
    S.add_tool(spec, beta, 0)
    S.add_geoms(spec, geoms, 0)
    red = dict(contype=0, conaffinity=0, rgba=[0.85, 0.15, 0.1, 1], group=1)
    for s in seams:
        if s['kind'] == 'line':
            spec.worldbody.add_geom(type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.0012, 0, 0],
                                    fromto=list(s['p0'] + [0, 0, 0.0005]) + list(s['p1'] + [0, 0, 0.0005]), **red)
        else:
            th = np.linspace(0, 2 * np.pi, 49)
            for a, b in zip(th[:-1], th[1:]):
                pa = s['c'] + s['r'] * np.array([np.cos(a), np.sin(a), 0]) + [0, 0, 0.0005]
                pb = s['c'] + s['r'] * np.array([np.cos(b), np.sin(b), 0]) + [0, 0, 0.0005]
                spec.worldbody.add_geom(type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.0012, 0, 0],
                                        fromto=list(pa) + list(pb), **red)
    for _, p in pads:
        spec.worldbody.add_geom(type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[0.0009, 0.0002, 0], pos=list(p),
                                contype=0, conaffinity=0, rgba=[0.85, 0.65, 0.2, 1], group=1)
    return spec.compile()


def pose_on(tk, tip, ax):
    for q in S.branches(tk, tip, ax, 0.0):
        if tk.clearance(q) >= S.CLEAR:
            return q
    return None


def shot(m, q, lookat, az, el, dist):
    d = mujoco.MjData(m)
    d.qpos[:5] = q
    d.qpos[5] = S.Kin().q_for_gap(S.JAW_GAP)
    mujoco.mj_forward(m, d)
    cam = mujoco.MjvCamera()
    cam.type = mujoco.mjtCamera.mjCAMERA_FREE
    cam.lookat[:] = lookat
    cam.azimuth, cam.elevation, cam.distance = az, el, dist
    opt = mujoco.MjvOption()
    for g in range(6):
        opt.geomgroup[g] = 1 if g in (0, 1, 2) else 0
    with mujoco.Renderer(m, H, W) as r:
        r.update_scene(d, cam, opt)
        return Image.fromarray(r.render())


if __name__ == '__main__':
    a = S.a
    os.makedirs(a.out, exist_ok=True)
    seams, wgeoms = S.weld_parts()
    pads, sgeoms = S.solder_parts()
    panels = []
    # a: 45 deg neck, mid S1 (radial seam); b: 90 deg neck, mid S4 (diagonal); c: 45 deg neck on pad J1.4
    for beta, kind, which, az, el, dist, label in (
            (45, 'weld', 0, 215, -22, 0.42, 'a  45° neck on seam S1'),
            (90, 'weld', 3, 200, -22, 0.42, 'b  90° neck on seam S4'),
            (45, 'solder', 'J1.4', 215, -26, 0.40, 'c  45° neck on pad J1.4')):
        if kind == 'weld':
            tk = S.ToolKin(beta, wgeoms)
            smp = S.seam_samples(seams[which])
            mid = smp[len(smp) // 2]
            q = pose_on(tk, mid['tip'], mid['axis'])
            m = scene_model(beta, wgeoms, seams)
            look = mid['P']
        else:
            tk = S.ToolKin(beta, sgeoms)
            P = dict(pads)[which]
            q = None
            for k in range(24):
                ax = S.solder_axis(np.radians(15 * k))
                q = pose_on(tk, P, ax)
                if q is not None:
                    print('pad azimuth', 15 * k)
                    break
            m = scene_model(beta, sgeoms, pads=pads)
            look = P
        print(label, None if q is None else np.round(np.degrees(q), 1))
        img = shot(m, q, look + np.array([-0.04, 0, 0.05]), az, el, dist)
        dr = ImageDraw.Draw(img)
        try:
            font = ImageFont.load_default(size=30)
        except TypeError:
            font = ImageFont.load_default()
        dr.rectangle([0, 0, W, 48], fill=(255, 255, 255))
        dr.text((16, 8), label, fill=(20, 20, 20), font=font)
        panels.append(img)
    out = Image.new('RGB', (W * len(panels), H), 'white')
    for i, p in enumerate(panels):
        out.paste(p, (i * W, 0))
    out.save(os.path.join(a.out, 'seam_setup.png'), optimize=True)
    print('saved', os.path.join(a.out, 'seam_setup.png'))
