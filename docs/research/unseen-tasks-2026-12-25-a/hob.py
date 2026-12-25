"""Hob: put the small saucepan on the burner of a table-top hob and turn the hob on (unseen task, not learned from a
video: SKILL is empty).

Set-up: a flat electric hob (a low box) stands on the table with one round burner plate, raised 4 mm, near one end of
its top and an upright bar-shaped knob near the other end. The knob is off: its bar lies along the hob's short side. A
small saucepan with a straight handle stands on the table beside the hob. The task: put the pan on the burner, centred,
its handle pointing away from the knob, and turn the knob a quarter turn clockwise (seen from above), so that its bar
lies along the hob's long side.

The hob is a free body (it can be shoved); the knob is a child body on a vertical hinge with dry friction. Its range
goes on past a quarter turn (no stop at 90 deg). Only finish() reads the simulator's object state.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, add_ring, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'dropped', 'hob_moved', 'pan_not_on_burner', 'pan_off_centre',
            'handle_wrong', 'knob_wrong', 'time_limit')
METRICS = ('pan_off_mm', 'pan_dz_mm', 'pan_tilt_deg', 'handle_err_deg', 'knob_deg', 'hob_shift_mm', 'hob_turn_deg',
           'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
STAND_S = 0.5
WALL = 0.003                      # pan wall and bottom
BURNER_T = 0.004                  # burner plate above the hob's top
CENTRE_TOL = 0.010                # pan's axis from the burner's centre (m)
REST_TOL = 0.003                  # pan's bottom from the burner's top (m)
TILT_MAX = 3.0                    # deg
HANDLE_TOL = 35.0                 # handle from the direction burner <- knob (deg)
KNOB_ON, KNOB_TOL = 90.0, 10.0    # deg clockwise from off
MOVED_TOL, TURNED_TOL = 0.010, 4.0   # hob shoved (m, deg)


@dataclass
class HobScene:
    length: float = 0.17
    width: float = 0.11
    height: float = 0.027
    burner_r: float = 0.034
    burner_x: float = -0.03       # burner's centre along the hob's long side (hob frame, knob at +x)
    knob_x: float = 0.058
    bar_l: float = 0.038          # knob bar: length, thickness, height
    bar_t: float = 0.010
    bar_h: float = 0.020
    knob0: float = 0.0            # rad, the bar's error from exactly off
    knob_friction: float = 0.015  # N m
    hob_xy: tuple = (0.18, 0.0)
    hob_yaw: float = np.pi / 2    # azimuth of the hob's long side, burner -> knob
    hob_mass: float = 2.4
    pan_r: float = 0.030
    pan_h: float = 0.05
    handle_l: float = 0.032       # beyond the wall
    handle_w: float = 0.010
    pan_xy: tuple = (0.15, -0.15)
    pan_yaw: float = 0.0          # azimuth of the handle
    pan_mass: float = 0.08
    friction: float = 0.7
    hob_rgba: tuple = (0.9, 0.9, 0.88, 1)
    pan_rgba: tuple = (0.75, 0.2, 0.15, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    def axes(self):
        x = np.array([np.cos(self.hob_yaw), np.sin(self.hob_yaw)])
        return x, np.array([-x[1], x[0]])


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    hobs = [(0.90, 0.90, 0.88, 1), (0.30, 0.31, 0.33, 1), (0.62, 0.64, 0.66, 1)]
    pans = [(0.75, 0.20, 0.15, 1), (0.20, 0.40, 0.70, 1), (0.80, 0.62, 0.25, 1), (0.25, 0.55, 0.40, 1)]
    for _ in range(5000):
        L, W = rng.uniform(0.165, 0.180), rng.uniform(0.100, 0.112)
        rh, ah = rng.uniform(0.165, 0.195), np.radians(rng.uniform(-30, 20))
        side = float(rng.choice([-1, 1]))
        yaw = ah + side * np.pi / 2 + np.radians(rng.uniform(-15, 15))
        burner_r = rng.uniform(0.032, 0.036)
        s = HobScene(length=L, width=W, height=rng.uniform(0.022, 0.030), burner_r=burner_r,
                     burner_x=-L / 2 + burner_r + rng.uniform(0.012, 0.018), knob_x=L / 2 - rng.uniform(0.026, 0.030),
                     bar_l=rng.uniform(0.034, 0.042), bar_t=rng.uniform(0.009, 0.013), bar_h=rng.uniform(0.018, 0.022),
                     knob0=np.radians(rng.uniform(-3, 3)), knob_friction=rng.uniform(0.008, 0.025),
                     hob_xy=(float(rh * np.cos(ah)), float(rh * np.sin(ah))), hob_yaw=float(yaw),
                     hob_mass=rng.uniform(1.8, 3.0), pan_r=rng.uniform(0.027, 0.032), pan_h=rng.uniform(0.044, 0.054),
                     handle_l=rng.uniform(0.028, 0.036), handle_w=rng.uniform(0.009, 0.012),
                     pan_yaw=float(rng.uniform(-np.pi, np.pi)), pan_mass=rng.uniform(0.05, 0.12),
                     friction=rng.uniform(0.5, 0.9), hob_rgba=hobs[int(rng.integers(len(hobs)))],
                     pan_rgba=pans[int(rng.integers(len(pans)))], cam_pos=cp, cam_target=ct)
        rp, ap = rng.uniform(0.13, 0.21), np.radians(rng.uniform(-65, 60))
        p = rp * np.array([np.cos(ap), np.sin(ap)])
        x, y = s.axes()
        c = np.asarray(s.hob_xy)
        corners = np.array([c + a * x * L / 2 + b * y * W / 2 for a in (-1, 1) for b in (-1, 1)])
        if np.linalg.norm(corners, axis=1).min() < 0.085 or corners[:, 0].min() < 0.06:
            continue
        if corners[:, 1].min() < ROI[2] + 0.02 or corners[:, 1].max() > ROI[3] - 0.01:
            continue
        # the pan (body and handle) at least 3 cm of free table from the hob
        h = np.array([np.cos(s.pan_yaw), np.sin(s.pan_yaw)])
        free = min(np.hypot(max(abs((q - c) @ x) - L / 2, 0), max(abs((q - c) @ y) - W / 2, 0)) - m
                   for q, m in ((p, s.pan_r), (p + h * (s.pan_r + s.handle_l), 0.005)))
        if free < 0.030:
            continue
        ends = np.array([p, p + h * (s.pan_r + s.handle_l)])
        if not (ends[:, 0].min() > ROI[0] + 0.03 and ends[:, 1].min() > ROI[2] + 0.04
                and ends[:, 1].max() < ROI[3] - 0.03 and np.linalg.norm(ends, axis=1).min() > 0.095):
            continue
        s.pan_xy = (float(p[0]), float(p[1]))
        return s
    raise RuntimeError('no scene')


def _quat(a):
    return [float(np.cos(a / 2)), 0, 0, float(np.sin(a / 2))]


def build(s: HobScene):
    spec = base_spec(center=(0.17, -0.02, 0.04))
    spec.option.noslip_iterations = 5
    wb = spec.worldbody
    B, C = mujoco.mjtGeom.mjGEOM_BOX, mujoco.mjtGeom.mjGEOM_CYLINDER
    L, W, H = s.length, s.width, s.height
    hob = wb.add_body(name='hob', pos=[*s.hob_xy, 0.0], quat=_quat(s.hob_yaw))
    hob.add_freejoint(name='hob')
    hob.explicitinertial = True
    hob.mass = s.hob_mass
    hob.ipos = [0, 0, H / 2]
    hob.inertia = [s.hob_mass * (W ** 2 + H ** 2) / 12, s.hob_mass * (L ** 2 + H ** 2) / 12,
                   s.hob_mass * (L ** 2 + W ** 2) / 12]
    fr = dict(friction=[0.7, 0.005, 0.0001], condim=4, group=1)
    hob.add_geom(name='hob_body', type=B, size=[L / 2, W / 2, H / 2], pos=[0, 0, H / 2], rgba=list(s.hob_rgba),
                 **dict(fr, friction=[1.0, 0.005, 0.0001]))             # rubber feet
    hob.add_geom(name='burner', type=C, size=[s.burner_r, BURNER_T / 2], pos=[s.burner_x, 0, H + BURNER_T / 2],
                 rgba=[0.12, 0.12, 0.13, 1], **fr)
    # the knob: hinge about the vertical, positive = clockwise seen from above
    kn = hob.add_body(name='knob', pos=[s.knob_x, 0, H + 0.0005], quat=_quat(np.pi / 2 - s.knob0))
    kn.add_joint(name='knob', type=mujoco.mjtJoint.mjJNT_HINGE, axis=[0, 0, -1], ref=s.knob0, limited=True,
                 range=[-np.radians(6), np.radians(130)], frictionloss=s.knob_friction, damping=0.002, armature=1e-5)
    kn.explicitinertial = True
    kn.mass = 0.02
    kn.ipos = [0, 0, s.bar_h / 2]
    kn.inertia = [4e-6, 4e-6, 5e-6]
    kn.add_geom(name='knob', type=B, size=[s.bar_l / 2, s.bar_t / 2, s.bar_h / 2], pos=[0, 0, s.bar_h / 2],
                rgba=[0.55, 0.12, 0.10, 1] if s.pan_rgba[0] < 0.5 else [0.15, 0.15, 0.17, 1],
                solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2], **fr)

    # the pan: a hollow cylinder with a straight handle along the body's x
    r, h, m = s.pan_r, s.pan_h, s.pan_mass
    pan = wb.add_body(name='pan', pos=[*s.pan_xy, 0.0002], quat=_quat(s.pan_yaw))
    pan.add_freejoint(name='pan')
    pan.explicitinertial = True
    pan.mass = m
    pan.ipos = [0.003, 0, 0.42 * h]
    ixx = m * (3 * r ** 2 + h ** 2) / 12
    pan.inertia = [ixx, ixx * 1.2, m * r ** 2 / 2 * 1.2]
    add_ring(pan, 'pan', r, h, WALL, n_seg=28, rgba=s.pan_rgba, friction=s.friction, group=1,
             solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    pan.add_geom(name='pan_handle', type=B, size=[(s.handle_l + 0.001) / 2, s.handle_w / 2, 0.0035],
                 pos=[r + (s.handle_l - 0.001) / 2, 0, h - 0.0145], rgba=[0.12, 0.12, 0.12, 1], group=1, condim=4,
                 friction=[s.friction, 0.005, 0.0001])
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def finish(rb, d, truth, s, log, result, recorder):
    """Success, STAND_S s after the program returned, everything measured in the hob's own frame: the pan stands on the
    burner plate (bottom within 3 mm of its top, tilt under 3 deg), its axis within 10 mm of the burner's centre, its
    handle within 35 deg of pointing straight away from the knob; the knob is 80-100 deg clockwise from off; the hob
    was not shoved (under 10 mm and 4 deg). Failure labels in this order: the program's own label, hob_moved,
    pan_not_on_burner, pan_off_centre, handle_wrong, knob_wrong."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    knob = float(np.degrees(d.qpos[rb.m.jnt_qposadr[rb.m.joint('knob').id]]))
    ph, Rh = truth('hob')
    pp, Rp = truth('pan')
    shift = float(np.linalg.norm(ph[:2] - np.asarray(s.hob_xy)))
    x0, _ = s.axes()
    turned = float(np.degrees(abs(np.arctan2(x0[0] * Rh[1, 0] - x0[1] * Rh[0, 0], x0 @ Rh[:2, 0]))))
    q = Rh.T @ (pp - ph)
    off = float(np.hypot(q[0] - s.burner_x, q[1]))
    dz = float(q[2] - s.height - BURNER_T)
    tilt = float(np.degrees(np.arccos(np.clip(Rp[2, 2], -1, 1))))
    hd = Rh.T @ Rp[:, 0]
    herr = float(np.degrees(abs(np.arctan2(hd[1], -hd[0]))))
    result.update(pan_off_mm=round(off * 1000, 1), pan_dz_mm=round(dz * 1000, 1), pan_tilt_deg=round(tilt, 1),
                  handle_err_deg=round(herr, 1), knob_deg=round(knob, 1), hob_shift_mm=round(shift * 1000, 1),
                  hob_turn_deg=round(turned, 1))
    if result['failure'] is None:
        if shift > MOVED_TOL or turned > TURNED_TOL:
            result['failure'] = 'hob_moved'
        elif abs(dz) > REST_TOL or tilt > TILT_MAX or off > s.burner_r:
            result['failure'] = 'pan_not_on_burner'
        elif off > CENTRE_TOL:
            result['failure'] = 'pan_off_centre'
        elif herr > HANDLE_TOL:
            result['failure'] = 'handle_wrong'
        elif abs(knob - KNOB_ON) > KNOB_TOL:
            result['failure'] = 'knob_wrong'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
